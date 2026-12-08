"use client";

import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { IconMic, IconX } from "@/components/ui/Icons";
import { Input } from "@/components/ui/Input";
import { Markdown } from "@/components/ui/Markdown";
import {
  ApiError,
  createChat,
  deleteChat,
  getChatMessages,
  listChats,
  sendChatMessage,
  type Chat,
  type ChatMessage,
  type ExecuteInput,
  type SendChatResponse,
} from "@/lib/api";
import { useMicRecorder } from "@/lib/use-mic-recorder";
import { cn } from "@/lib/utils";

/**
 * Chat: a conversation with CopyCat that remembers context.
 *
 * Each chat keeps its own history. The backend sends the recent messages, a
 * summary of older ones and your remembered facts to the skill resolver, so
 * follow-ups like "do the same for the other folder" work. "New chat" starts
 * clean (remembered facts still apply; manage them in Settings).
 */

type Pending = { id: string; text: string };

function Bubble({
  message,
  onPlay,
}: {
  message: ChatMessage;
  onPlay?: () => void;
}) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-accent px-4 py-2 text-small text-white">
          {message.content}
        </p>
      </div>
    );
  }

  const success = message.meta?.success;
  const skills = message.meta?.skills ?? [];

  return (
    <div className="flex justify-start">
      <div className="max-w-[90%] rounded-lg border border-line bg-surface px-4 py-3">
        {(success != null || skills.length > 0) && (
          <div className="mb-2 flex flex-wrap items-center gap-2">
            {success != null && (
              <Badge tone={success ? "success" : "error"}>
                {success ? "Success" : "Failed"}
              </Badge>
            )}
            {skills.map((skill) => (
              <Badge key={`${skill.name}-${skill.environment}`} tone="info">
                {skill.name} · {skill.environment}
              </Badge>
            ))}
          </div>
        )}
        <Markdown className="text-small text-ink-secondary">
          {message.content}
        </Markdown>
        {onPlay && (
          <Button
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={onPlay}
          >
            Play reply
          </Button>
        )}
      </div>
    </div>
  );
}

export function ChatView() {
  const [chats, setChats] = useState<Chat[] | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [pending, setPending] = useState<Pending | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [audio, setAudio] = useState<
    Record<string, { b64: string; mime: string | null }>
  >({});

  // The chat the user is looking at right now. Replies that arrive for a chat
  // they have since left must not be drawn into the new one.
  const activeRef = useRef<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const { recording, micUnavailable, start, stop } = useMicRecorder();

  const busy = pending !== null;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, pending]);

  const openChat = useCallback((chatId: string | null) => {
    activeRef.current = chatId;
    setActiveId(chatId);
    setMessages([]);
    setError(null);
    if (!chatId) return;
    setLoadingMessages(true);
    getChatMessages(chatId)
      .then((rows) => {
        if (activeRef.current === chatId) setMessages(rows);
      })
      .catch((err) => {
        if (activeRef.current === chatId) {
          setError(
            err instanceof ApiError ? err.message : "Couldn’t load this chat.",
          );
        }
      })
      .finally(() => {
        if (activeRef.current === chatId) setLoadingMessages(false);
      });
  }, []);

  // Load the chat list once, and open the most recent chat. (setState runs in
  // the promise callback, not synchronously in the effect body.)
  useEffect(() => {
    let cancelled = false;
    listChats()
      .then((list) => {
        if (cancelled) return;
        setChats(list);
        if (list.length > 0) openChat(list[0].id);
      })
      .catch((err) => {
        if (cancelled) return;
        setChats([]);
        setError(err instanceof ApiError ? err.message : "Couldn’t load chats.");
      });
    return () => {
      cancelled = true;
    };
  }, [openChat]);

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

  const send = useCallback(
    async (input: ExecuteInput, label: string) => {
      setError(null);
      setPending({ id: `pending-${Date.now()}`, text: label });

      let chatId = activeRef.current;
      try {
        if (!chatId) {
          const created = await createChat();
          chatId = created.id;
          activeRef.current = chatId;
          setActiveId(chatId);
          setChats((current) => [created, ...(current ?? [])]);
        }

        const response: SendChatResponse = await sendChatMessage(chatId, input);

        setChats((current) => [
          response.chat,
          ...(current ?? []).filter((chat) => chat.id !== response.chat.id),
        ]);
        if (activeRef.current === chatId) {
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
        }
      } catch (err) {
        if (activeRef.current === chatId || chatId === null) {
          setError(
            err instanceof Error && err.message
              ? err.message
              : "Something went wrong.",
          );
        }
      } finally {
        setPending(null);
      }
    },
    [playAudio],
  );

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const value = text.trim();
    if (!value || busy || recording) return;
    setText("");
    void send({ command: value, modality: "text" }, value);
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
      (message) => setError(message),
    );
  }

  async function onDelete(chatId: string) {
    try {
      await deleteChat(chatId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn’t delete chat.");
      return;
    }
    const remaining = (chats ?? []).filter((chat) => chat.id !== chatId);
    setChats(remaining);
    if (activeRef.current === chatId) openChat(null);
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
      {/* Chat list */}
      <aside className="flex flex-col gap-3">
        <Button
          variant="secondary"
          onClick={() => openChat(null)}
          disabled={busy}
        >
          New chat
        </Button>
        <Card className="max-h-64 overflow-y-auto p-2 lg:max-h-[calc(100dvh-16rem)]">
          {chats === null && (
            <p className="p-3 text-small text-ink-muted">Loading…</p>
          )}
          {chats && chats.length === 0 && (
            <p className="p-3 text-small text-ink-muted">No chats yet.</p>
          )}
          <ul className="flex flex-col gap-1">
            {(chats ?? []).map((chat) => (
              <li key={chat.id} className="group relative">
                <button
                  type="button"
                  onClick={() => openChat(chat.id)}
                  disabled={busy}
                  aria-current={chat.id === activeId ? "true" : undefined}
                  className={cn(
                    "w-full truncate rounded-md px-3 py-2 pr-9 text-left text-small transition-colors duration-200",
                    chat.id === activeId
                      ? "bg-accent-soft font-medium text-accent"
                      : "text-ink-secondary hover:bg-beige hover:text-ink",
                  )}
                >
                  {chat.title}
                </button>
                <button
                  type="button"
                  onClick={() => void onDelete(chat.id)}
                  disabled={busy}
                  aria-label={`Delete chat “${chat.title}”`}
                  className="absolute right-1 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-ink-muted opacity-0 transition-opacity duration-200 hover:text-error focus-visible:opacity-100 group-hover:opacity-100"
                >
                  <IconX className="h-4 w-4" />
                </button>
              </li>
            ))}
          </ul>
        </Card>
      </aside>

      {/* Conversation */}
      <section className="flex min-h-[28rem] flex-col lg:h-[calc(100dvh-9rem)]">
        <Card className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-4">
          {loadingMessages && (
            <p className="text-small text-ink-muted">Loading messages…</p>
          )}

          {!loadingMessages && messages.length === 0 && !pending && (
            <div className="m-auto max-w-sm text-center">
              <h1 className="font-heading text-h3 font-bold text-ink">
                What would you like CopyCat to do?
              </h1>
              <p className="mt-2 text-small text-ink-secondary">
                Ask for something you&apos;ve taught it. Follow-ups like
                &ldquo;do the same for the other folder&rdquo; work within a
                chat.
              </p>
            </div>
          )}

          {messages.map((message) => (
            <Bubble
              key={message.id}
              message={message}
              onPlay={
                audio[message.id]
                  ? () => playAudio(audio[message.id].b64, audio[message.id].mime)
                  : undefined
              }
            />
          ))}

          {pending && (
            <>
              <div className="flex justify-end">
                <p className="max-w-[85%] whitespace-pre-wrap rounded-lg bg-accent px-4 py-2 text-small text-white">
                  {pending.text}
                </p>
              </div>
              <div className="flex justify-start" role="status">
                <p className="animate-pulse rounded-lg border border-line bg-surface px-4 py-3 text-small text-ink-muted">
                  CopyCat is working on it…
                </p>
              </div>
            </>
          )}
          <div ref={bottomRef} />
        </Card>

        {error && (
          <p role="alert" className="mt-3 whitespace-pre-wrap text-small text-error">
            {error}
          </p>
        )}

        <form onSubmit={onSubmit} className="mt-3 flex items-center gap-2">
          <button
            type="button"
            onClick={toggleRecording}
            disabled={micUnavailable || busy}
            aria-label={recording ? "Stop recording" : "Start recording"}
            aria-pressed={recording}
            title={micUnavailable ? "Microphone isn’t available here" : undefined}
            className={cn(
              "flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-accent text-white transition-colors duration-200 hover:bg-accent-hover disabled:opacity-40",
              recording && "animate-pulse-ring",
            )}
          >
            <IconMic className="h-5 w-5" />
          </button>
          <Input
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={
              recording ? "Listening… tap the mic to send" : "Message CopyCat"
            }
            aria-label="Message CopyCat"
            disabled={busy || recording}
          />
          <Button type="submit" disabled={!text.trim() || busy || recording}>
            Send
          </Button>
        </form>
      </section>
    </div>
  );
}
