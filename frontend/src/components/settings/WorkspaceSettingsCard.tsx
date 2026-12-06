"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { ApiError, getWorkspaceSetting, setWorkspaceSetting } from "@/lib/api";

export function WorkspaceSettingsCard() {
  const [saved, setSaved] = useState<string | null>(null);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    getWorkspaceSetting()
      .then((w) => {
        setSaved(w.path);
        setValue(w.path);
      })
      .catch(() =>
        setMessage({ kind: "error", text: "Couldn’t reach the backend to read the current folder." }),
      );
  }, []);

  async function save() {
    setBusy(true);
    setMessage(null);
    try {
      const w = await setWorkspaceSetting(value);
      setSaved(w.path);
      setValue(w.path);
      setMessage({ kind: "ok", text: "Workspace folder saved." });
    } catch (err) {
      setMessage({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not save the folder.",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-6">
      <h2 className="font-heading text-h3 font-bold text-ink">Workspace folder</h2>
      <p className="mt-2 max-w-2xl text-small text-ink-secondary">
        CopyCat only reads, moves and creates files inside this folder. Paste the full path of a
        folder on the machine running the CopyCat backend; it is created if it doesn’t exist.
      </p>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row">
        <Input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="/Users/you/Documents/CopyCat"
          aria-label="Workspace folder path"
          spellCheck={false}
        />
        <Button type="button" onClick={save} disabled={busy || !value.trim() || value === saved}>
          {busy ? "Saving…" : "Save"}
        </Button>
      </div>
      {message && (
        <p
          role={message.kind === "error" ? "alert" : "status"}
          className={`mt-3 text-small ${message.kind === "error" ? "text-error" : "text-ink-secondary"}`}
        >
          {message.text}
        </p>
      )}
    </Card>
  );
}
