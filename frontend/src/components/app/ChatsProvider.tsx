"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { ApiError, deleteChat, listChats, type Chat } from "@/lib/api";

/**
 * Chat list shared by the sidebar (recent chats) and the chat screen.
 *
 * `threadKey` changes when the user explicitly opens or starts a chat, which
 * remounts the thread with fresh state. `adoptChat` sets the active chat WITHOUT
 * changing it: used when the first message of a new chat creates the chat, so
 * the conversation on screen isn't thrown away mid-send.
 */

type ChatsContextValue = {
  chats: Chat[] | null;
  loadError: string | null;
  activeId: string | null;
  threadKey: number;
  openChat: (chatId: string | null) => void;
  adoptChat: (chat: Chat) => void;
  touchChat: (chat: Chat) => void;
  removeChat: (chatId: string) => Promise<void>;
  reload: () => void;
};

const ChatsContext = createContext<ChatsContextValue | null>(null);

export function useChats(): ChatsContextValue {
  const value = useContext(ChatsContext);
  if (!value) throw new Error("useChats must be used inside <ChatsProvider>");
  return value;
}

export function ChatsProvider({ children }: { children: ReactNode }) {
  const [chats, setChats] = useState<Chat[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [threadKey, setThreadKey] = useState(0);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let cancelled = false;
    listChats()
      .then((list) => {
        if (cancelled) return;
        setChats(list);
        setLoadError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setChats((current) => current ?? []);
        setLoadError(
          err instanceof ApiError ? err.message : "Couldn’t load your chats.",
        );
      });
    return () => {
      cancelled = true;
    };
  }, [reloadToken]);

  const openChat = useCallback((chatId: string | null) => {
    setActiveId(chatId);
    setThreadKey((key) => key + 1);
  }, []);

  const touchChat = useCallback((chat: Chat) => {
    setChats((current) => [
      chat,
      ...(current ?? []).filter((item) => item.id !== chat.id),
    ]);
  }, []);

  const adoptChat = useCallback(
    (chat: Chat) => {
      setActiveId(chat.id);
      touchChat(chat);
    },
    [touchChat],
  );

  const removeChat = useCallback(
    async (chatId: string) => {
      await deleteChat(chatId);
      setChats((current) => (current ?? []).filter((c) => c.id !== chatId));
      if (activeId === chatId) openChat(null);
    },
    [activeId, openChat],
  );

  const reload = useCallback(() => setReloadToken((n) => n + 1), []);

  const value = useMemo(
    () => ({
      chats,
      loadError,
      activeId,
      threadKey,
      openChat,
      adoptChat,
      touchChat,
      removeChat,
      reload,
    }),
    [chats, loadError, activeId, threadKey, openChat, adoptChat, touchChat, removeChat, reload],
  );

  return <ChatsContext.Provider value={value}>{children}</ChatsContext.Provider>;
}
