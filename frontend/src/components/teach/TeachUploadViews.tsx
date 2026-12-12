"use client";

import { useRef, useState, type DragEvent } from "react";
import { Button } from "@/components/ui/Button";
import {
  IconFile,
  IconUpload,
  IconVideo,
  IconX,
} from "@/components/ui/Icons";
import { cn, formatFileSize } from "@/lib/utils";

/**
 * Presentational states of the teach flow — FRONTEND_SPEC.md Phase 6.
 * The state machine lives in TeachUpload.tsx.
 */

export function DefaultDropZone({
  error,
  onFileAccepted,
}: {
  error: string | null;
  onFileAccepted: (file: File) => void;
}) {
  const [dragActive, setDragActive] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragActive(false);
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) {
      onFileAccepted(dropped);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div
        role="button"
        tabIndex={0}
        aria-label="Choose a screen recording to teach CopyCat"
        aria-describedby="teach-supported-files"
        onClick={() => inputRef.current?.click()}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragOver={(event) => {
          event.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={(event) => {
          event.preventDefault();
          setDragActive(false);
        }}
        onDrop={handleDrop}
        className={cn(
          "flex cursor-pointer flex-col items-start gap-5 rounded-xl border border-dashed border-line bg-surface px-6 py-10 transition-colors duration-200 sm:px-10 sm:py-14",
          "hover:border-accent",
          "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
          dragActive && "border-accent bg-accent-soft",
        )}
      >
        <IconUpload className="h-6 w-6 text-ink-secondary" />
        <div>
          <p className="font-heading text-[clamp(1.375rem,3vw,1.75rem)] font-bold leading-tight tracking-[-0.03em] text-ink">
            Drop a screen recording here
          </p>
          <p className="mt-1.5 text-small text-ink-secondary">
            or choose a file from your computer.
          </p>
        </div>
        <span className="inline-flex h-10 items-center rounded-lg bg-accent px-4 text-small font-medium text-on-accent">
          Choose a recording
        </span>
      </div>

      {error && (
        <p role="alert" className="text-small text-error">
          {error}
        </p>
      )}

      <p id="teach-supported-files" className="text-caption text-ink-muted">
        Any video file works (MP4, MOV, WebM). CopyCat learns multi-step
        workflows, so a recording of one click isn&rsquo;t enough.
      </p>

      <input
        ref={inputRef}
        type="file"
        accept="video/*"
        onChange={(event) => {
          const selected = event.target.files?.[0];
          // Reset so choosing the same file again still fires onChange.
          event.target.value = "";
          if (selected) {
            onFileAccepted(selected);
          }
        }}
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
      />
    </div>
  );
}

export function SelectedFileView({
  file,
  onRemove,
  onUpload,
}: {
  file: File;
  onRemove: () => void;
  onUpload: () => void;
}) {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center gap-3 border-y border-line py-4">
        <IconVideo className="h-5 w-5 shrink-0 text-ink-secondary" />
        <div className="min-w-0 flex-1">
          <p className="truncate font-medium text-ink">{file.name}</p>
          <p className="text-caption text-ink-muted">
            {formatFileSize(file.size)} · ready to upload
          </p>
        </div>
        <button
          type="button"
          onClick={onRemove}
          aria-label={`Remove ${file.name}`}
          className="flex h-8 w-8 items-center justify-center rounded-md text-ink-secondary transition-colors duration-200 hover:bg-hover hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <IconX className="h-4 w-4" />
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-4">
        <Button size="lg" onClick={onUpload}>
          <IconUpload className="h-5 w-5" />
          Teach CopyCat from this
        </Button>
        <p className="text-caption text-ink-muted">
          CopyCat will watch the recording and turn it into a skill to review.
        </p>
      </div>
    </div>
  );
}

export function UploadingView({
  file,
  progress,
  onCancel,
}: {
  file: File;
  /** 0–100 when the browser reports a known total; null → indeterminate. */
  progress: number | null;
  onCancel: () => void;
}) {
  const hasRealProgress = progress !== null;

  return (
    <div className="flex flex-col gap-5 border-y border-line py-6">
      <div>
        <p className="font-heading text-[1.375rem] font-bold leading-tight tracking-[-0.03em] text-ink">
          Watching your recording…
        </p>
        <p className="mt-1.5 max-w-md text-small text-ink-secondary">
          Once it&rsquo;s uploaded, CopyCat works out the workflow. This can take
          a little while.
        </p>
      </div>

      <div className="w-full max-w-md">
        {hasRealProgress ? (
          <div
            role="progressbar"
            aria-valuenow={progress}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Upload progress"
            className="h-1 w-full overflow-hidden rounded-full bg-hover"
          >
            <div
              className="h-full rounded-full bg-accent transition-[width] duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        ) : (
          <div className="h-1 w-full overflow-hidden rounded-full bg-hover">
            <div className="animate-indeterminate-slide h-full w-1/3 rounded-full bg-accent" />
          </div>
        )}
        <p className="mt-2 text-caption text-ink-muted">
          {hasRealProgress ? `${progress}% uploaded` : "Uploading…"}
        </p>
      </div>

      <div className="flex items-center gap-2 text-small text-ink-secondary">
        <IconFile className="h-4 w-4 shrink-0" />
        <span className="max-w-[16rem] truncate font-medium text-ink">
          {file.name}
        </span>
        <span className="shrink-0">· {formatFileSize(file.size)}</span>
      </div>

      <div>
        <Button variant="secondary" size="sm" onClick={onCancel}>
          Cancel upload
        </Button>
      </div>
    </div>
  );
}

export function UploadErrorView({
  message,
  fileName,
  onRetrySame,
  onStartOver,
}: {
  message: string;
  fileName: string | null;
  onRetrySame: () => void;
  onStartOver: () => void;
}) {
  return (
    <div className="flex flex-col items-start gap-4 border-y border-line py-6">
      <h2 className="font-heading text-[1.375rem] font-bold leading-tight tracking-[-0.03em] text-ink">
        The upload didn&rsquo;t complete
      </h2>
      <p role="alert" className="max-w-md text-small text-ink-secondary">
        {message}
      </p>
      {fileName && (
        <p className="font-mono text-caption text-ink-muted">{fileName}</p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        {fileName && (
          <Button size="sm" onClick={onRetrySame}>
            Try again
          </Button>
        )}
        <Button variant="secondary" size="sm" onClick={onStartOver}>
          {fileName ? "Choose a different file" : "Start over"}
        </Button>
      </div>
    </div>
  );
}
