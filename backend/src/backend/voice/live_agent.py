"""
Voice-to-voice front end for CopyCat: mic -> Gemini Live -> detects an
actionable request -> runs it through the real skill pipeline
(voice.command_bridge, the same pipeline POST /execute uses) -> reads out
any plan that changes files and waits for a spoken yes -> speaks the result back.

Run with: uv run python -m backend.voice
"""

import asyncio
import os
import traceback

import pyaudio
from google.genai import errors, types
from websockets.exceptions import WebSocketException

from backend.ai.gemini_client import create_gemini_client
from backend.env_config import ensure_env_loaded
from backend.voice.command_bridge import PreviewOutcome, preview_command, run_planned
from backend.voice.confirmation import VoiceConfirmation
from backend.voice.turn_guard import Decision, TurnGuard

ensure_env_loaded()

FORMAT = pyaudio.paInt16
CHANNELS = 1
SEND_SAMPLE_RATE = 16000
RECEIVE_SAMPLE_RATE = 24000
CHUNK_SIZE = 1024

LIVE_MODEL = os.getenv("VOICE_MODEL", "gemini-4-live")

# What a dropped or refused connection raises. Anything else is a bug and ends the call.
CONNECTION_ERRORS = (errors.APIError, WebSocketException, OSError, TimeoutError)
MAX_FAILED_CONNECTS = 6  # about 15 seconds of retrying

_pya: "pyaudio.PyAudio | None" = None


def get_pya() -> "pyaudio.PyAudio":
    """Open PortAudio on first use, not at import.

    Creating PyAudio() needs a sound device. Doing it at import broke every
    machine without one (CI runners, servers), because backend.main imports
    this module even when nobody is using voice.
    """
    global _pya
    if _pya is None:
        _pya = pyaudio.PyAudio()
    return _pya


def release_pya() -> None:
    global _pya
    if _pya is not None:
        _pya.terminate()
        _pya = None

# Both tools are blocking on purpose. As NON_BLOCKING calls the model kept talking
# while the tool ran and sometimes announced "I've created the folder" before
# anything had happened. Blocking makes it wait for the real result. The cost is
# that it stays quiet while a long browser skill runs.
RUN_COMMAND_TOOL = {
    "name": "run_command",
    "description": (
        "Performs a task the user has previously taught CopyCat - checking "
        "messages, organizing files, anything demonstrated and accepted as "
        "a skill. Use this whenever the user asks you to actually DO "
        "something, not just answer a question. Pass their request through "
        "close to verbatim, so it can be matched against learned skills."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": (
                    "The user's request, e.g. 'read my top 5 LinkedIn "
                    "messages' or 'rename my New folder to ZipSems'"
                ),
            }
        },
        "required": ["command"],
    },
}

CONFIRM_TOOL = {
    "name": "confirm_pending_run",
    "description": (
        "Answers the go-ahead question after run_command said it is "
        "awaiting_confirmation. Call it ONLY after the user has actually "
        "answered out loud: approve=true if they said yes, approve=false if "
        "they said no or want to cancel. Never call it on your own."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "approve": {
                "type": "boolean",
                "description": "True if the user said yes, false if they said no.",
            }
        },
        "required": ["approve"],
    },
}

CONFIG = types.LiveConnectConfig(
    response_modalities=["AUDIO"],
    input_audio_transcription=types.AudioTranscriptionConfig(),
    output_audio_transcription=types.AudioTranscriptionConfig(),
    # Without this an audio session ends after 15 minutes.
    context_window_compression=types.ContextWindowCompressionConfig(
        sliding_window=types.SlidingWindow()
    ),
    system_instruction=(
        "You are CopyCat, a voice assistant that executes tasks the user "
        "has taught you by demonstration. When the user asks for something "
        "actionable, call run_command with their request, briefly "
        "acknowledge you're on it, and keep talking naturally while it "
        "runs. When the result comes back, report it out loud in a short, "
        "natural sentence. Keep all replies short and conversational. "
        "If run_command comes back awaiting_confirmation, read the plan to "
        "the user exactly as given, ask whether to go ahead, then wait for "
        "their spoken answer. Only after they answer, call "
        "confirm_pending_run. If it says it has not heard a clear yes, ask "
        "the user again; never insist and never approve for them. "
        "Rules you must always follow: "
        "(1) Every time the user asks for something to be done, call "
        "run_command again with that request, even if you ran or cancelled "
        "the very same request earlier in this conversation. Never skip the "
        "call because it was done, tried or cancelled before. "
        "(2) Never say you are running, creating, moving, trying again or "
        "have finished anything unless a tool call in this turn did it and "
        "its result says so. If you did not call a tool for the user's "
        "latest request, call it now instead of talking about it. "
        "(3) When the user answers yes or no to a plan you read out, call "
        "confirm_pending_run straight away. "
        "(4) If you did not clearly hear the user, ask them to repeat it "
        "instead of guessing. "
        "(5) Do not answer for the user or thank them if they did not "
        "speak."
    ),
    tools=[{"function_declarations": [RUN_COMMAND_TOOL, CONFIRM_TOOL]}],
)


class VoiceSession:
    def __init__(self, user_id: str | None = None):
        # Whose skills a spoken command may run (None = auth disabled).
        self.user_id = user_id
        self.audio_in_queue = None
        self.out_queue = None
        self.session = None
        self.audio_stream = None
        self.model_speaking = False
        # File changes are read out and wait for a spoken yes (voice/confirmation.py).
        self.confirmation = VoiceConfirmation(user_id, run_planned)
        # Catches turns where the model talks instead of calling a tool (turn_guard.py).
        self.guard = TurnGuard(self.confirmation)
        self._model_words: list[str] = []
        # Off by default: with speakers the mic would hear CopyCat and it would
        # interrupt itself. With headphones, VOICE_BARGE_IN=true lets you cut in.
        self.barge_in = os.getenv("VOICE_BARGE_IN", "false").strip().lower() == "true"
        self.interruptions = 0
        # Reconnecting (see _stay_connected).
        self._handle: str | None = None  # restores the model's memory
        self._leaving = False  # the server said it is about to disconnect
        self._mid_turn = False
        self._received = False
        self._tool_tasks: set[asyncio.Task] = set()
        self._notes: list[str] = []  # for the model, once reconnected

    def heard(self, text: str) -> None:
        """Feed one chunk of the user's speech to everything that listens."""

        self.confirmation.hear(text)
        self.guard.heard(text)

    def mic_open(self) -> bool:
        return self.barge_in or not self.model_speaking

    def drop_pending_audio(self) -> None:
        """Throw away speech the user has talked over, so it is never played."""

        while not self.audio_in_queue.empty():
            self.audio_in_queue.get_nowait()

    async def _tell_model(self, text: str) -> None:
        if self.session is not None:
            try:
                await self.session.send_realtime_input(text=text)
                return
            except CONNECTION_ERRORS:
                pass
        self._notes.append(text)

    async def _correct_turn(self, decision: Decision) -> None:
        """The model's turn ended without acting on what the user said."""

        if decision.kind == "nudge":
            print(f"[guard] no tool call for: {decision.utterance!r}; asking again\n")
            await self._tell_model(
                "You said you were doing that, but you did not call a tool. The "
                f"user asked: \"{decision.utterance}\". Call run_command now with "
                "their request."
            )
            return

        approve = decision.kind == "approve"
        spoken = await asyncio.to_thread(self.confirmation.resolve, approve)
        self.guard.tool_called()
        print(f"[guard confirm approve={approve}] {spoken}\n")
        await self._tell_model(
            "The user answered the plan out loud and it has been handled. "
            f"Tell them this in one short sentence: {spoken}"
        )

    async def listen_mic(self):
        mic_info = get_pya().get_default_input_device_info()
        self.audio_stream = await asyncio.to_thread(
            get_pya().open,
            format=FORMAT,
            channels=CHANNELS,
            rate=SEND_SAMPLE_RATE,
            input=True,
            input_device_index=mic_info["index"],
            frames_per_buffer=CHUNK_SIZE,
        )
        while True:
            data = await asyncio.to_thread(
                self.audio_stream.read, CHUNK_SIZE, exception_on_overflow=False
            )
            if not self.mic_open():
                continue
            # Not while disconnected: old audio must not arrive on the new call.
            if self.session is not None:
                await self.out_queue.put(data)

    async def send_to_model(self):
        while True:
            data = await self.out_queue.get()
            await self.session.send_realtime_input(
                audio=types.Blob(data=data, mime_type="audio/pcm;rate=16000")
            )

    async def handle_tool_call(self, tool_call):
        session = self.session  # the only connection that can take the reply
        for fc in tool_call.function_calls:
            args = dict(fc.args or {})
            self.guard.tool_called()

            if fc.name == "run_command":
                command = args.get("command", "")
                print(f"\n[planning command] {command}")

                # preview_command is sync and the browser executor spins up its
                # own event loop internally - can't call it directly inside this
                # already-running loop, so hand it off to a thread.
                outcome = await asyncio.to_thread(
                    preview_command, command, "voice", user_id=self.user_id
                )

                if isinstance(outcome, PreviewOutcome):
                    spoken = self.confirmation.propose(command, outcome)
                    print(f"[awaiting yes/no] {spoken}\n")
                    response = {
                        "result": spoken,
                        "awaiting_confirmation": True,
                        "note": (
                            "Nothing has run yet. Read the plan, ask the user, "
                            "then call confirm_pending_run with their answer."
                        ),
                    }
                else:
                    print(f"[command done] {outcome.reply.speakable}\n")
                    response = {"result": outcome.reply.speakable}

            elif fc.name == "confirm_pending_run":
                approve = bool(args.get("approve"))
                spoken = await asyncio.to_thread(self.confirmation.resolve, approve)
                print(f"[confirm approve={approve}] {spoken}\n")
                response = {
                    "result": spoken,
                    "note": (
                        "That request is finished and nothing is waiting. If "
                        "the user asks for it again, call run_command again."
                    ),
                }

            else:
                continue

            await self._reply(session, fc, response)

    async def _reply(self, session, call, response: dict) -> None:
        if session is self.session and session is not None:
            try:
                await session.send_tool_response(
                    function_responses=[
                        types.FunctionResponse(
                            id=call.id,
                            name=call.name,
                            response=response,
                            scheduling="WHEN_IDLE",
                        )
                    ]
                )
                return
            except CONNECTION_ERRORS:
                pass
        # The call reconnected while the tool ran, so tell the model in words.
        if response.get("awaiting_confirmation"):
            await self._ask_again()
        else:
            await self._tell_model(
                "The connection dropped while a task ran. It is finished, so do "
                f"not run it again. Tell the user: {response['result']}"
            )

    async def _ask_again(self) -> None:
        """The user may not have heard the plan, so only a new yes counts."""

        await self._tell_model(
            "The connection dropped. A plan is still waiting and nothing has run. "
            "Read it to the user again and wait for their answer: "
            f"{self.confirmation.repeat()}"
        )

    async def receive_from_model(self):
        while True:
            turn = self.session.receive()
            async for response in turn:
                if response.data is not None:
                    self.audio_in_queue.put_nowait(response.data)

                update = response.session_resumption_update
                if update and update.resumable and update.new_handle:
                    self._handle = update.new_handle
                if response.go_away is not None:
                    self._leaving = True

                sc = response.server_content
                self._received = True
                if sc is not None or response.tool_call is not None:
                    self._mid_turn = not (sc and sc.turn_complete)
                if sc is not None:
                    if sc.interrupted:
                        self.interruptions += 1
                        self.drop_pending_audio()
                    if sc.input_transcription and sc.input_transcription.text:
                        print(f"You said:    {sc.input_transcription.text}")
                        self.heard(sc.input_transcription.text)
                    if sc.output_transcription and sc.output_transcription.text:
                        print(f"CopyCat said: {sc.output_transcription.text}")
                        self._model_words.append(sc.output_transcription.text)
                    if sc.turn_complete:
                        said, self._model_words = "".join(self._model_words), []
                        decision = self.guard.decide(said)
                        if decision is not None:
                            asyncio.create_task(self._correct_turn(decision))

                if response.tool_call is not None:
                    # Recorded now, not inside the task: the turn can end before
                    # the task starts, and the guard must not mistake that for
                    # a turn with no tool call.
                    self.guard.tool_called()
                    task = asyncio.create_task(self.handle_tool_call(response.tool_call))
                    self._tool_tasks.add(task)
                    task.add_done_callback(self._tool_tasks.discard)

                # Move to a new connection between turns, not in the middle of one.
                if self._leaving and not self._mid_turn and not self._tool_tasks:
                    return

            while not self.audio_in_queue.empty():
                self.audio_in_queue.get_nowait()

    async def play_audio(self):
        stream = await asyncio.to_thread(
            get_pya().open,
            format=FORMAT,
            channels=CHANNELS,
            rate=RECEIVE_SAMPLE_RATE,
            output=True,
        )
        while True:
            chunk = await self.audio_in_queue.get()
            self.model_speaking = True
            await asyncio.to_thread(stream.write, chunk)
            if self.audio_in_queue.empty():
                await asyncio.sleep(0.3)
                if self.audio_in_queue.empty():
                    self.model_speaking = False

    async def _pump(self) -> None:
        """Move audio both ways until the connection has to be replaced."""

        tasks = [
            asyncio.create_task(self.send_to_model()),
            asyncio.create_task(self.receive_from_model()),
        ]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _catch_up(self, dropped: bool) -> None:
        """Bring the model up to date on a new connection."""

        self._model_words = []
        self.guard.tool_called()  # forget speech from the old connection
        notes, self._notes = self._notes, []
        for note in notes:
            await self._tell_model(note)
        if self.confirmation.waiting:
            await self._ask_again()
        elif dropped and not notes:
            await self._tell_model(
                "The connection dropped for a moment. Say so in one short sentence "
                "and ask the user to repeat anything you did not answer."
            )

    async def _stay_connected(self, client) -> None:
        """Keep one live connection open, replacing it when it ends."""

        connected_before, dropped, failures = False, False, 0
        while True:
            self._received = self._leaving = self._mid_turn = False
            config = CONFIG.model_copy(
                update={"session_resumption": types.SessionResumptionConfig(handle=self._handle)}
            )
            try:
                async with client.aio.live.connect(model=LIVE_MODEL, config=config) as session:
                    while not self.out_queue.empty():
                        self.out_queue.get_nowait()
                    self.session = session
                    if connected_before:
                        print("Reconnected.\n")
                        await self._catch_up(dropped)
                    connected_before = True
                    await self._pump()
                dropped, failures = False, 0  # the server asked us to move
            except CONNECTION_ERRORS as error:
                # A first connection that fails is a setup problem (key, model).
                if not connected_before:
                    raise
                failures = 1 if self._received else failures + 1
                if failures >= MAX_FAILED_CONNECTS:
                    raise
                if failures > 2:
                    self._handle = None  # it may be what is being refused
                dropped = not self._leaving
                print(f"\nConnection lost ({error}). Reconnecting...")
                self.drop_pending_audio()
                await asyncio.sleep(min(0.5 * 2 ** (failures - 1), 8))
            finally:
                self.session = None

    async def run(self):
        print("Connecting to CopyCat voice... Ctrl+C to hang up.\n")
        # Created here, not at import: a missing Gemini key must not stop the
        # whole API from starting for users on other providers.
        client = create_gemini_client()
        self.audio_in_queue = asyncio.Queue()
        self.out_queue = asyncio.Queue(maxsize=20)

        async with asyncio.TaskGroup() as tg:
            tg.create_task(self._stay_connected(client))
            tg.create_task(self.listen_mic())
            tg.create_task(self.play_audio())


def main():
    session = VoiceSession()
    try:
        asyncio.run(session.run())
    except KeyboardInterrupt:
        print("\nCall ended.")
    except ExceptionGroup as eg:
        for e in eg.exceptions:
            traceback.print_exception(e)
    finally:
        if session.audio_stream:
            session.audio_stream.close()
        release_pya()


if __name__ == "__main__":
    main()
