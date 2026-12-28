"use client";

import { Orb } from "@/components/ui/Brand";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useChats } from "@/components/app/ChatsProvider";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { IconCheck, IconMic, IconSend, IconX } from "@/components/ui/Icons";
import { Markdown } from "@/components/ui/Markdown";
import { PlanPreviewCard } from "@/components/chat/PlanPreviewCard";
import { RunStepsToggle } from "@/components/chat/RunStepsToggle";
import {
  ApiError,
  cancelChatRun,
  confirmChatRun,
  createChat,
  getChatMessages,
  getSkills,
  isPlanPreview,
  sendChatMessage,
  type ChatMessage,
  type ExecuteInput,
  type PlanPreviewResponse,
  type SavedSkill,
  type SendChatResponse,
} from "@/lib/api";
import { getConfirmChanges } from "@/lib/run-settings";
import { useMicRecorder } from "@/lib/use-mic-recorder";
import { cn } from "@/lib/utils";

/**
 * Chat: the home screen. Ink is you, cocoa is CopyCat (same idea as the landing
 * page). Your messages are a soft chip on the right; CopyCat's replies are plain
 * text beside the cat head, and a run ends in a one-line receipt. No bubbles
 * with tails, no cards around everything.
 */

const ENV_LABEL: Record<string, string> = {
  macos: "on your Mac",
  windows: "on Windows",
  browser: "in the browser",
};

function Avatar() {
  return <Orb className="mt-0.5 h-6 w-6" />;
}

function UserMessage({ text }: { text: string }) {
  return (
    <div className="animate-rise flex justify-end">
      <p className="max-w-[80%] whitespace-pre-wrap rounded-2xl bg-hover px-4 py-2.5 text-base text-ink">
        {text}
      </p>
    </div>
  );
}

function AssistantMessage({
  message,
  onPlay,
}: {
  message: ChatMessage;
  onPlay?: () => void;
}) {
  const success = message.meta?.success;
  const skills = message.meta?.skills ?? [];

  return (
    <div className="animate-rise flex gap-3">
      <Avatar />
      <div className="min-w-0 flex-1">
        <Markdown className="text-base text-ink">{message.content}</Markdown>

        {(success != null || skills.length > 0) && (
          <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-line pt-3 text-small">
            {success != null && (
              <span
                className={cn(
                  "flex items-center gap-1.5 font-medium",
                  success ? "text-success" : "text-error",
                )}
              >
                {success ? (
                  <>
                    <IconCheck className="h-3.5 w-3.5" /> Done
                  </>
                ) : (
                  <>
                    <IconX className="h-3.5 w-3.5" /> Failed
                  </>
                )}
              </span>
            )}
            {skills.map((skill) => (
              <span
                key={`${skill.name}-${skill.environment}`}
                className="flex items-baseline gap-2"
              >
                <span className="font-medium text-ink">{skill.name}</span>
                <span className="font-mono text-caption text-ink-muted">
                  {ENV_LABEL[skill.environment] ?? skill.environment}
                </span>
              </span>
            ))}
            <Link
              href="/app/activity"
              className="ml-auto font-medium text-accent hover:text-accent-hover"
            >
              View in Activity
            </Link>
          </div>
        )}

        <RunStepsToggle runs={message.meta?.runs ?? []} />

        {onPlay && (
          <button
            type="button"
            onClick={onPlay}
            className="mt-2 text-small font-medium text-accent hover:text-accent-hover"
          >
            Play reply
          </button>
        )}
      </div>
    </div>
  );
}

function Working() {
  return (
    <div className="flex gap-3" role="status">
      <Avatar />
      <div className="pt-0.5">
        <p className="text-base text-ink-secondary">Working on it</p>
        <div className="mt-2 h-px w-44 overflow-hidden bg-line" aria-hidden="true">
          <div className="animate-indeterminate-slide h-px w-1/4 bg-accent" />
        </div>
      </div>
    </div>
  );
}

function EmptyChat({
  skills,
  onPick,
}: {
  skills: SavedSkill[] | null;
  onPick: (text: string) => void;
}) {
  const ready = (skills ?? []).filter((s) => s.status === "accepted").slice(0, 5);
  const none = skills !== null && ready.length === 0;

  return (
    <div className="animate-rise my-auto w-full py-6">
      <Orb className="h-9 w-9" />
      <h1 className="mt-5 max-w-[14ch] text-[clamp(2.25rem,6vw,3.5rem)] leading-[1.02] text-ink">
        {none ? "Teach CopyCat a chore." : "What should we get done?"}
      </h1>
      {none ? (
        <>
          <p className="mt-4 max-w-md text-body-lg text-ink-secondary">
            CopyCat runs things you&apos;ve shown it once. Teach your first one
            and it will be listed here, ready to run.
          </p>
          <div className="mt-6">
            <Button href="/app/teach" size="lg">
              Teach a skill
            </Button>
          </div>
        </>
      ) : (
        <>
          <p className="mt-4 max-w-md text-body-lg text-ink-secondary">
            Pick something you&apos;ve taught it, or type your own request below.
          </p>
          {ready.length > 0 && (
            <ul className="mt-8 divide-y divide-line border-y border-line">
              {ready.map((skill) => (
                <li key={skill.id}>
                  <button
                    type="button"
                    onClick={() => onPick(skill.name)}
                    className="group flex w-full items-center justify-between gap-4 py-3.5 text-left"
                  >
                    <span className="text-[16px] font-medium text-ink">{skill.name}</span>
                    <span className="flex shrink-0 items-center gap-3">
                      <span className="font-mono text-caption text-ink-muted">
                        {ENV_LABEL[skill.environment] ?? skill.environment}
                      </span>
                      <span className="text-small font-medium text-accent opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
                        Run
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

function subscribeToSettings(onChange: () => void) {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

/** One conversation. Remounted (via `key`) whenever the user opens another chat. */
function ChatThread() {
  const { activeId, adoptChat, touchChat } = useChats();

  // The chat this thread is showing. Starts as the one the user opened (or null
  // for a new chat) and is set when our first message creates the chat.
  const chatRef = useRef<string | null>(activeId);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(activeId !== null);
  const [pending, setPending] = useState<string | null>(null);
  // A plan that changes files, shown for the user's go-ahead before it runs.
  const [preview, setPreview] = useState<{
    chatId: string;
    response: PlanPreviewResponse;
  } | null>(null);
  // /app?ask=... pre-fills the box (used by "Run in chat" on the Skills page).
  const searchParams = useSearchParams();
  const [text, setText] = useState(() => searchParams.get("ask") ?? "");
  const [error, setError] = useState<{ message: string; canRetry?: boolean } | null>(null);
  const [skills, setSkills] = useState<SavedSkill[] | null>(null);
  const [audio, setAudio] = useState<Record<string, { b64: string; mime: string | null }>>({});

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  // The last typed request, so a failed send can be retried with one click.
  const lastRequest = useRef<{ input: ExecuteInput; label: string } | null>(null);
  const { recording, micUnavailable, start, stop } = useMicRecorder();

  const confirmChanges = useSyncExternalStore(subscribeToSettings, getConfirmChanges, () => true);
  const busy = pending !== null || preview !== null;

  // Load this chat's messages (or, for a new chat, the skills for suggestions).
  useEffect(() => {
    let cancelled = false;
    const chatId = chatRef.current;
    if (chatId) {
      getChatMessages(chatId)
        .then((rows) => {
          if (!cancelled) setMessages(rows);
        })
        .catch((err) => {
          if (cancelled) return;
          setError({
            message:
              err instanceof ApiError ? err.message : "Couldn’t load this chat.",
          });
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    } else {
      getSkills()
        .then((rows) => {
          if (!cancelled) setSkills(rows);
        })
        .catch(() => {
          if (!cancelled) setSkills([]);
        });
    }
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, pending]);

  const playAudio = useCallback((b64: string, mime: string | null) => {
    try {
      const el = audioRef.current ?? new Audio();
      audioRef.current = el;
      el.src = `data:${mime ?? "audio/wav"};base64,${b64}`;
      el.currentTime = 0;
      void el.play().catch(() => {});
    } catch {
      /* audio unavailable; the text still shows */
    }
  }, []);

  const applyResponse = useCallback(
    (response: SendChatResponse) => {
      touchChat(response.chat);
      setMessages((current) => [
        ...current,
        response.user_message,
        response.assistant_message,
      ]);
      if (response.audio_b64) {
        setAudio((current) => ({
          ...current,
          [response.assistant_message.id]: {
            b64: response.audio_b64 as string,
            mime: response.audio_mime,
          },
        }));
        playAudio(response.audio_b64, response.audio_mime);
      }
    },
    [touchChat, playAudio],
  );

  const send = useCallback(
    async (input: ExecuteInput, label: string) => {
      setError(null);
      setPending(label);
      lastRequest.current = { input, label };
      try {
        let chatId = chatRef.current;
        if (!chatId) {
          const created = await createChat();
          chatId = created.id;
          chatRef.current = chatId;
          adoptChat(created);
        }
        const response = await sendChatMessage(chatId, input, {
          preview: getConfirmChanges(),
        });
        if (isPlanPreview(response)) {
          setPreview({ chatId, response });
          return;
        }
        applyResponse(response);
      } catch (err) {
        setError({
          message:
            err instanceof Error && err.message
              ? err.message
              : "Something went wrong. Please try again.",
          canRetry: typeof input !== "string" && Boolean(input.command),
        });
      } finally {
        setPending(null);
      }
    },
    [adoptChat, applyResponse],
  );

  async function runPreview() {
    if (!preview) return;
    const { chatId, response } = preview;
    setPreview(null);
    setError(null);
    setPending(response.command);
    try {
      applyResponse(await confirmChatRun(chatId, response.token));
    } catch (err) {
      setError({
        message:
          err instanceof Error && err.message
            ? err.message
            : "Something went wrong. Please try again.",
      });
    } finally {
      setPending(null);
    }
  }

  function cancelPreview() {
    if (!preview) return;
    const { chatId, response } = preview;
    setPreview(null);
    setText(response.command); // back in the box so it can be edited
    void cancelChatRun(chatId, response.token).catch(() => {});
  }

  function retry() {
    const last = lastRequest.current;
    if (last) void send(last.input, last.label);
  }

  function submit() {
    const value = text.trim();
    if (!value || busy || recording) return;
    setText("");
    void send({ command: value, modality: "text" }, value);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    submit();
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter makes a new line.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  function toggleRecording() {
    if (recording) {
      stop();
      return;
    }
    void start(
      async (audioB64) => {
        await send(
          { audio_b64: audioB64, audio_format: "wav", modality: "voice" },
          "Voice message…",
        );
      },
      (message) => setError({ message }),
    );
  }

  const isEmpty = !loading && messages.length === 0 && !pending && !preview;

  return (
    <div className="flex h-[calc(100dvh-3rem)] flex-col lg:h-dvh">
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-8 md:px-8">
        <div className="mx-auto flex min-h-full w-full max-w-[760px] flex-col gap-7">
          {loading && (
            <p role="status" className="text-small text-ink-muted">
              Loading messages…
            </p>
          )}

          {isEmpty && (
            <EmptyChat
              skills={skills}
              onPick={(value) => {
                setText("");
                void send({ command: value, modality: "text" }, value);
              }}
            />
          )}

          {messages.map((message) =>
            message.role === "user" ? (
              <UserMessage key={message.id} text={message.content} />
            ) : (
              <AssistantMessage
                key={message.id}
                message={message}
                onPlay={
                  audio[message.id]
                    ? () => playAudio(audio[message.id].b64, audio[message.id].mime)
                    : undefined
                }
              />
            ),
          )}

          {preview && (
            <>
              <UserMessage text={preview.response.command} />
              <div className="flex gap-3">
                <Avatar />
                <PlanPreviewCard
                  plans={preview.response.preview.plans}
                  onRun={() => void runPreview()}
                  onCancel={cancelPreview}
                />
              </div>
            </>
          )}

          {pending && (
            <>
              <UserMessage text={pending} />
              <Working />
            </>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      <div className="px-4 pb-4 md:px-8 md:pb-6">
        <div className="mx-auto w-full max-w-[760px]">
          {error && (
            <div className="mb-3">
              <ErrorBanner onRetry={error.canRetry ? retry : undefined}>{error.message}</ErrorBanner>
            </div>
          )}
          <form
            onSubmit={onSubmit}
            className="rounded-2xl border border-line bg-surface p-3 shadow-card transition-colors duration-150 focus-within:border-accent focus-within:ring-2 focus-within:ring-accent-soft"
          >
            <textarea
              ref={inputRef}
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={onKeyDown}
              rows={1}
              placeholder={
                recording
                  ? "Listening… tap the mic to send"
                  : "Ask for something you’ve taught it…"
              }
              aria-label="Message CopyCat"
              disabled={busy || recording}
              className="block max-h-48 min-h-11 w-full resize-none bg-transparent px-1.5 py-1.5 text-[16px] text-ink outline-none placeholder:text-ink-muted disabled:opacity-60"
            />
            <div className="mt-1 flex items-center justify-between gap-3">
              <p className="whitespace-nowrap px-1.5 text-caption text-ink-muted">
                <span className="hidden sm:inline">
                  {confirmChanges
                    ? "File changes and cross-site runs are shown first. "
                    : "Runs start straight away. "}
                </span>
                <Link
                  href="/app/settings"
                  className="text-ink-secondary underline underline-offset-2 hover:text-ink"
                >
                  Safe runs
                  <span className="sm:hidden"> {confirmChanges ? "on" : "off"}</span>
                </Link>
              </p>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={toggleRecording}
                  disabled={micUnavailable || busy}
                  aria-label={recording ? "Stop recording and send" : "Speak your request"}
                  aria-pressed={recording}
                  title={micUnavailable ? "Microphone isn’t available here" : undefined}
                  className={cn(
                    "flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink-secondary transition-colors duration-150 hover:bg-hover hover:text-ink disabled:opacity-40",
                    recording && "animate-pulse-ring bg-accent text-on-accent hover:bg-accent-hover hover:text-on-accent",
                  )}
                >
                  <IconMic className="h-[18px] w-[18px]" />
                </button>
                <button
                  type="submit"
                  disabled={!text.trim() || busy || recording}
                  aria-label="Send"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-accent text-on-accent transition-colors duration-150 hover:bg-accent-hover disabled:opacity-40"
                >
                  <IconSend className="h-4 w-4" />
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}

export function ChatView() {
  const { threadKey } = useChats();
  return <ChatThread key={threadKey} />;
}
