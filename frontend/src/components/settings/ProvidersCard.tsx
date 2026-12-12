"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import {
  ApiError,
  addProvider,
  getProviders,
  makeProviderPrimary,
  removeProvider,
  type ProvidersResponse,
} from "@/lib/api";

export function ProvidersCard() {
  const [data, setData] = useState<ProvidersResponse | null>(null);
  const [kind, setKind] = useState("openai");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getProviders()
      .then(setData)
      .catch(() => setError("Couldn’t reach the backend to load AI providers."));
  }, []);

  const preset = data?.presets.find((p) => p.kind === kind);

  async function run(action: () => Promise<ProvidersResponse>, onDone?: () => void) {
    setBusy(true);
    setError(null);
    try {
      setData(await action());
      onDone?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  function add() {
    void run(
      () => addProvider({ kind, model, api_key: apiKey, base_url: baseUrl }),
      () => {
        setApiKey("");
        setModel("");
        setBaseUrl("");
      },
    );
  }

  return (
    <section>
      <h2 className="text-[1.5rem] leading-tight text-ink">AI providers</h2>
      <p className="mt-2 max-w-xl text-small text-ink-secondary">
        Bring your own key. CopyCat tries providers from the top; if one fails or hits a limit it
        falls back to the next. Keys are stored only on the machine running the backend and are
        never shown again. Each key is tested before it is saved.
      </p>

      {data && data.providers.length === 0 && (
        <p className="mt-6 border-y border-dashed border-line py-6 text-small text-ink-secondary">
          No provider yet — add one below, or set GEMINI_API_KEY in backend/.env.
        </p>
      )}

      {data && data.providers.length > 0 && (
        <ul className="mt-6 divide-y divide-line border-y border-line">
          {data.providers.map((p) => (
            <li key={p.id} className="flex flex-wrap items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <p className="truncate text-small font-medium text-ink">
                  {p.label} <span className="font-normal text-ink-secondary">· {p.model}</span>
                </p>
                <p className="text-caption text-ink-muted">
                  {p.key_hint ? `Key ${p.key_hint}` : "No key"}
                  {p.base_url ? ` · ${p.base_url}` : ""}
                  {p.source === "env" ? " · from backend/.env" : ""}
                </p>
                {p.warnings.map((w) => (
                  <p key={w} role="note" className="mt-1 text-caption text-warning">
                    {w}
                  </p>
                ))}
              </div>
              {p.primary && (
                <span className="text-caption font-medium text-accent">Primary</span>
              )}
              {p.source === "saved" && (
                <div className="flex gap-2">
                  {!p.primary && (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={busy}
                      onClick={() => void run(() => makeProviderPrimary(p.id))}
                    >
                      Make primary
                    </Button>
                  )}
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={busy}
                    onClick={() => void run(() => removeProvider(p.id))}
                  >
                    Remove
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <h3 className="mt-10 text-small font-medium text-ink-secondary">Add a provider</h3>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <select
          aria-label="Provider"
          value={kind}
          onChange={(e) => {
            setKind(e.target.value);
            setModel("");
          }}
          className="h-9 w-full rounded-md border border-line bg-surface px-3 text-base text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent-soft"
        >
          {data?.presets.map((p) => (
            <option key={p.kind} value={p.kind}>
              {p.label}
            </option>
          ))}
        </select>
        <Input
          aria-label="Model"
          value={model}
          onChange={(e) => setModel(e.target.value)}
          placeholder={preset?.default_model || "model name"}
          spellCheck={false}
        />
        {preset?.needs_key !== false && (
          <Input
            aria-label="API key"
            type="password"
            autoComplete="off"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="API key"
          />
        )}
        {preset?.needs_base_url && (
          <Input
            aria-label="Base URL"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder={kind === "ollama" ? "http://localhost:11434" : "http://localhost:1234/v1"}
            spellCheck={false}
          />
        )}
      </div>
      {preset?.note && <p className="mt-2 text-caption text-ink-muted">{preset.note}</p>}

      <div className="mt-4 flex items-center gap-3">
        <Button type="button" onClick={add} disabled={busy || !data}>
          {busy ? "Testing…" : "Test & add"}
        </Button>
      </div>
      {error && (
        <p role="alert" className="mt-3 text-small text-error">
          {error}
        </p>
      )}
    </section>
  );
}
