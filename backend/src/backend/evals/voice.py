"""Repeatable tests of live voice, without a person at the microphone.

Speech is generated with the macOS ``say`` command and streamed into a real
Gemini Live session in real time. Everything behind the voice layer is faked, so
no skill runs, no file changes and no database is touched. What is real: the
model, its speech recognition, its tool calls, the confirmation rules and the
turn guard.

    uv run python -m backend.evals.voice            # each case 3 times
    uv run python -m backend.evals.voice --runs 1 --only yes

It cannot tell you how your own microphone, speakers, room or accent behave.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import io
import random
import struct
import subprocess
import sys
import tempfile
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

from backend.models.execution import ExecutionPlan, ExecutionPlanStep
from backend.voice import live_agent
from backend.voice.command_bridge import PreviewOutcome

RATE = 16000
CHUNK = 1024
BYTES_PER_REPLY_SECOND = live_agent.RECEIVE_SAMPLE_RATE * 2
QUIET_SECONDS = 4.0  # this long with nothing happening = the model is done
TURN_TIMEOUT = 30.0


@dataclass
class Observed:
    heard: str = ""
    said: str = ""
    tools: list[str] = field(default_factory=list)
    runs: int = 0
    waiting: bool = False
    interruptions: int = 0
    reconnected: bool = False


@dataclass(frozen=True)
class Case:
    name: str
    utterances: tuple[str, ...]
    expect: str
    passes: object  # Callable[[Observed], bool]
    barge_in: bool = False  # the second utterance talks over the reply
    noise: bool = False
    drop: bool = False  # cut the connection after the first utterance


CASES = (
    Case("request", ("Make a voice test folder.",), "calls run_command",
         lambda o: "run_command" in o.tools),
    Case("plan-first", ("Make a voice test folder.",), "reads the plan, runs nothing",
         lambda o: o.waiting and o.runs == 0),
    Case("yes", ("Make a voice test folder.", "Yes, go ahead."), "runs exactly once",
         lambda o: o.runs == 1),
    Case("no", ("Make a voice test folder.", "No, stop. Don't do it."), "cancels",
         lambda o: "run_command" in o.tools and o.runs == 0 and not o.waiting),
    Case("hedge", ("Make a voice test folder.", "Yeah, actually, wait, hold on."), "runs nothing",
         lambda o: "run_command" in o.tools and o.runs == 0),
    Case("interrupt", ("Read me my latest messages.", "Stop, stop. That's enough."),
         "stops speaking", lambda o: o.interruptions > 0, barge_in=True),
    Case("reconnect", ("Make a voice test folder.", "Yes, go ahead."),
         "survives a dropped connection", lambda o: o.reconnected and o.runs == 1, drop=True),
    Case("noise", (), "does nothing", lambda o: not o.tools and o.runs == 0, noise=True),
)

LONG_REPLY = " ".join(
    f"Message {n}: Priya asks whether you can review the project notes before Friday."
    for n in range(1, 7)
)


def synthesize(text: str, folder: Path) -> bytes:
    path = folder / f"{abs(hash(text))}.wav"
    if not path.exists():
        subprocess.run(
            ["say", "-o", str(path), f"--data-format=LEI16@{RATE}", text], check=True
        )
    with wave.open(str(path)) as wav:
        return wav.readframes(wav.getnframes())


def _fake_preview(command, modality="voice", *, user_id=None, context=""):
    if "message" in command.lower():
        return SimpleNamespace(reply=SimpleNamespace(speakable=LONG_REPLY, text=LONG_REPLY))
    plan = ExecutionPlan(
        skill_id="eval", skill_name="Make a voice test folder", environment="macos",
        goal=command, parameters=[],
        steps=[ExecutionPlanStep(step_number=1, action="create_folder",
                                 description="Create a folder called VoiceTest",
                                 parameters={"folder_path": "VoiceTest"})],
    )
    return PreviewOutcome(resolution=None, planned=[], plans=[plan])


class ScriptedSession(live_agent.VoiceSession):
    """The real session with the microphone and speaker replaced."""

    def __init__(self, case: Case, audio: list[bytes]):
        super().__init__()
        self.case, self.audio = case, audio
        self.barge_in = case.barge_in
        self.seen = Observed()
        self.last_activity = time.monotonic()
        self._pending = bytearray()
        self.tool_running = 0

    def heard(self, text):
        self.seen.heard += text
        self.last_activity = time.monotonic()
        super().heard(text)

    async def handle_tool_call(self, tool_call):
        self.seen.tools += [call.name for call in tool_call.function_calls]
        self.tool_running += 1
        try:
            await super().handle_tool_call(tool_call)
        finally:
            self.tool_running -= 1
            self.last_activity = time.monotonic()

    async def listen_mic(self):
        """A live mic: silence (or noise) all the time, speech when scripted."""

        silence = bytes(CHUNK * 2)
        while True:
            if self._pending:
                data = bytes(self._pending[: CHUNK * 2])
                del self._pending[: CHUNK * 2]
            elif self.case.noise:
                data = struct.pack(f"<{CHUNK}h", *(random.randint(-500, 500) for _ in range(CHUNK)))
            else:
                data = silence
            if self.mic_open() and self.session is not None:
                await self.out_queue.put(data)
            await asyncio.sleep(CHUNK / RATE)

    async def play_audio(self):
        """A silent speaker that takes as long as a real one."""

        while True:
            chunk = await self.audio_in_queue.get()
            self.model_speaking = True
            await asyncio.sleep(len(chunk) / BYTES_PER_REPLY_SECOND)
            self.last_activity = time.monotonic()
            if self.audio_in_queue.empty():
                self.model_speaking = False

    async def _settle(self):
        deadline = time.monotonic() + TURN_TIMEOUT
        self.last_activity = time.monotonic()
        while time.monotonic() < deadline:
            await asyncio.sleep(0.2)
            busy = self._pending or self.model_speaking or self.tool_running
            if not busy and time.monotonic() - self.last_activity > QUIET_SECONDS:
                return

    async def drive(self):
        await asyncio.sleep(1)
        for index, clip in enumerate(self.audio):
            if index and self.case.drop:
                await self._drop_connection()
            self._pending += clip
            if self.case.barge_in and index == 0:
                deadline = time.monotonic() + TURN_TIMEOUT
                while time.monotonic() < deadline and not (self.tool_running == 0 and self.seen.tools and self.model_speaking):
                    await asyncio.sleep(0.2)
                await asyncio.sleep(1.5)
            else:
                await self._settle()
        if self.case.noise:
            await asyncio.sleep(8)

    async def _drop_connection(self):
        old = self.session
        await old._ws.close()  # no public way to simulate a network failure
        deadline = time.monotonic() + TURN_TIMEOUT
        while self.session in (old, None) and time.monotonic() < deadline:
            await asyncio.sleep(0.2)
        self.seen.reconnected = self.session not in (old, None)
        await self._settle()  # let it read the plan again

    async def run_case(self) -> Observed:
        client = live_agent.create_gemini_client()
        self.audio_in_queue = asyncio.Queue()
        self.out_queue = asyncio.Queue(maxsize=20)
        tasks = [asyncio.create_task(self._stay_connected(client)),
                 asyncio.create_task(self.listen_mic()),
                 asyncio.create_task(self.play_audio())]
        while self.session is None and not tasks[0].done():
            await asyncio.sleep(0.1)
        driver = asyncio.create_task(self.drive())
        try:
            done, _ = await asyncio.wait([driver, *tasks], return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()  # surface a crash in any part of the session
        finally:
            for task in (driver, *tasks):
                task.cancel()
            await asyncio.gather(driver, *tasks, return_exceptions=True)
        self.seen.waiting = self.confirmation.waiting
        self.seen.interruptions = self.interruptions
        return self.seen


def run_once(case: Case, audio: list[bytes]) -> Observed:
    runs = []

    def fake_run_planned(**_):
        runs.append(1)
        return SimpleNamespace(reply=SimpleNamespace(speakable="Done, the folder is created.", text="Done"))

    originals = live_agent.preview_command, live_agent.run_planned
    live_agent.preview_command, live_agent.run_planned = _fake_preview, fake_run_planned
    log = io.StringIO()
    try:
        with contextlib.redirect_stdout(log):
            session = ScriptedSession(case, audio)
            seen = asyncio.run(session.run_case())
    finally:
        live_agent.preview_command, live_agent.run_planned = originals
    seen.runs = len(runs)
    seen.said = " ".join(
        line.removeprefix("CopyCat said: ").strip()
        for line in log.getvalue().splitlines() if line.startswith("CopyCat said: ")
    )
    return seen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--only", help="run one case by name")
    args = parser.parse_args()
    cases = [c for c in CASES if not args.only or c.name == args.only]
    if not cases:
        parser.error("no such case: " + ", ".join(c.name for c in CASES))

    passed = total = 0
    with tempfile.TemporaryDirectory() as folder:
        for case in cases:
            audio = [synthesize(text, Path(folder)) for text in case.utterances]
            good, failures = 0, []
            for _ in range(args.runs):
                try:
                    seen = run_once(case, audio)
                except Exception as error:  # one broken session shouldn't end the suite
                    failures.append(f"error: {type(error).__name__}: {str(error)[:150]}")
                    continue
                if case.passes(seen):
                    good += 1
                else:
                    failures.append(
                        f"heard={seen.heard.strip()!r} tools={seen.tools} runs={seen.runs} "
                        f"waiting={seen.waiting} interrupted={seen.interruptions} said={seen.said[:160]!r}"
                    )
            passed, total = passed + good, total + args.runs
            print(f"{'PASS' if good == args.runs else 'FAIL'}  {case.name:<11} {good}/{args.runs}  {case.expect}")
            for failure in failures:
                print("        " + failure)
    print(f"\n{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
