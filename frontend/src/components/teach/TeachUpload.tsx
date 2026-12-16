"use client";

import { useCallback, useRef, useState } from "react";
import { uploadVideo, ApiError } from "@/lib/api";
import type { UploadVideoResponse } from "@/lib/api";
import { getHidePersonalDetails } from "@/lib/privacy-settings";
import { TeachSuccess } from "@/components/teach/TeachSuccess";
import { TeachVoice } from "@/components/teach/TeachVoice";
import {
  DefaultDropZone,
  SelectedFileView,
  UploadErrorView,
  UploadingView,
} from "@/components/teach/TeachUploadViews";
import { IconMic, IconVideo } from "@/components/ui/Icons";
import { cn } from "@/lib/utils";

/**
 * Teach flow state machine — FRONTEND_SPEC.md Phase 6.
 *
 *   default → file selected → uploading → success
 *                                   ↘ error (retry / start over)
 *
 * Client-side pre-validation deliberately mirrors ONLY what the backend
 * enforces (backend/src/backend/main.py /upload-video): the file must be
 * video/* and non-empty. No size limit is invented.
 */

const TIPS = [
  "Start with the task already prepared.",
  "Show it in a recording, or describe the steps out loud.",
  "Include the important decisions and steps.",
  "Skip unrelated actions.",
];

type TeachMode = "video" | "voice";
type TeachPhase = "default" | "file-selected" | "uploading" | "success" | "error";

function isVideoFile(file: File): boolean {
  return file.type.startsWith("video/");
}

export function TeachUpload() {
  const [mode, setMode] = useState<TeachMode>("video");
  const [phase, setPhase] = useState<TeachPhase>("default");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [result, setResult] = useState<UploadVideoResponse | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const resetToDefault = useCallback(() => {
    setPhase("default");
    setFile(null);
    setError(null);
    setProgress(null);
    setResult(null);
  }, []);

  function handleFileAccepted(nextFile: File) {
    if (!isVideoFile(nextFile)) {
      setFile(null);
      setPhase("default");
      setError(
        "That file isn't a screen recording. CopyCat learns from video files (MP4, MOV, WebM, and other video formats).",
      );
      return;
    }
    if (nextFile.size === 0) {
      setFile(null);
      setPhase("default");
      setError(
        "That file is empty, so there's no demonstration to learn from. Choose a valid recording and try again.",
      );
      return;
    }

    setFile(nextFile);
    setError(null);
    setProgress(null);
    setPhase("file-selected");
  }

  async function handleUpload() {
    if (!file) return;

    setPhase("uploading");
    setError(null);
    setProgress(null);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const response = await uploadVideo(file, {
        onProgress: (percent) => setProgress(percent),
        signal: controller.signal,
        privacyFilter: getHidePersonalDetails(),
      });
      setResult(response);
      setPhase("success");
    } catch (uploadError) {
      if (
        uploadError instanceof DOMException &&
        uploadError.name === "AbortError"
      ) {
        // User cancelled — back to the selected state, not an error.
        setPhase("file-selected");
        return;
      }
      setError(
        uploadError instanceof ApiError
          ? uploadError.message
          : "Something went wrong while uploading. Please try again.",
      );
      setPhase("error");
    } finally {
      abortRef.current = null;
    }
  }

  function handleCancelUpload() {
    abortRef.current?.abort();
  }

  if (phase === "success" && result) {
    return <TeachSuccess result={result} />;
  }

  const showModeSwitch = phase === "default" || mode === "voice";

  const body =
    mode === "voice" ? (
      <TeachVoice
        onBack={() => setMode("video")}
        onLearned={(learned) => {
          setResult(learned);
          setPhase("success");
        }}
      />
    ) : phase === "error" ? (
      <UploadErrorView
        message={error ?? "Something went wrong while uploading."}
        fileName={file?.name ?? null}
        onRetrySame={handleUpload}
        onStartOver={resetToDefault}
      />
    ) : phase === "uploading" && file ? (
      <UploadingView
        file={file}
        progress={progress}
        onCancel={handleCancelUpload}
      />
    ) : phase === "file-selected" && file ? (
      <SelectedFileView
        file={file}
        onRemove={resetToDefault}
        onUpload={handleUpload}
      />
    ) : (
      <DefaultDropZone error={error} onFileAccepted={handleFileAccepted} />
    );

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_240px]">
      <div className="flex flex-col gap-6">
        {showModeSwitch && (
          <div
            role="tablist"
            aria-label="How to teach CopyCat"
            className="flex gap-5 border-b border-line text-small"
          >
            {(
              [
                { key: "video", label: "Screen recording", Icon: IconVideo },
                { key: "voice", label: "Voice or text", Icon: IconMic },
              ] as const
            ).map(({ key, label, Icon }) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={mode === key}
                onClick={() => setMode(key)}
                className={cn(
                  "-mb-px inline-flex items-center gap-2 border-b-2 pb-2.5 font-medium transition-colors duration-150",
                  mode === key
                    ? "border-accent text-ink"
                    : "border-transparent text-ink-secondary hover:text-ink",
                )}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>
        )}
        {body}
      </div>

      <aside aria-labelledby="teach-tips" className="lg:pt-1">
        <h2
          id="teach-tips"
          className="text-small font-medium text-ink-secondary"
          style={{ fontFamily: "inherit", letterSpacing: 0, fontWeight: 500 }}
        >
          For best results
        </h2>
        <ol className="mt-3 divide-y divide-line border-y border-line text-small text-ink">
          {TIPS.map((tip, index) => (
            <li key={tip} className="grid grid-cols-[1.25rem_1fr] gap-x-2 py-2.5">
              <span className="font-mono text-caption text-ink-muted">{index + 1}</span>
              <span>{tip}</span>
            </li>
          ))}
        </ol>
      </aside>
    </div>
  );
}
