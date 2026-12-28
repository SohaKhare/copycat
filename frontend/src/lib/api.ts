/**
 * Backend API client — FRONTEND_SPEC.md Phase 6 (Backend Integration).
 *
 * Types mirror the existing FastAPI implementation exactly; nothing here is
 * invented. See backend/src/backend/main.py:
 *
 *   POST /upload-video   multipart field "file" (must be a video/* file)
 *     200 -> { message, video_id, original_filename, frames_extracted,
 *              analysis: { goal, observations, candidate_skills },
 *              saved_skills: [...skill rows...] }
 *     400 -> { detail }   (non-video content type, or processing ValueError)
 *     503 -> { detail }   (Gemini temporarily unavailable)
 *
 * Requests go through the same-origin `/api-backend` proxy (next.config.ts)
 * unless NEXT_PUBLIC_API_URL points directly at a CORS-enabled backend.
 */

import { getAccessToken, signOutAndRedirect } from "@/lib/supabase";

const API_PROXY_PREFIX = "/api-backend";
const DIRECT_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

function apiUrl(path: string): string {
  return DIRECT_API_URL
    ? `${DIRECT_API_URL}${path}`
    : `${API_PROXY_PREFIX}${path}`;
}

/** Mirrors backend.models.learning.CandidateSkillStep. */
export type CandidateSkillStep = {
  step_number: number;
  action: string;
  description: string;
  observed_data?: Record<string, unknown> | null;
};

/** Mirrors backend.models.learning.CandidateSkill. */
export type CandidateSkill = {
  id?: string | null;
  name: string;
  description: string;
  environment: string;
  steps: CandidateSkillStep[];
  confidence: string;
  requires_user_validation?: boolean;
  status?: string;
};

/** Mirrors backend.models.learning.LearningResult. */
export type LearningAnalysis = {
  goal: string;
  observations: unknown[];
  candidate_skills: CandidateSkill[];
};

/** A row created by backend.storage.skills.create_skill (Supabase insert). */
export type SavedSkill = {
  id: string;
  name: string;
  description: string;
  steps: Record<string, unknown>[];
  success_criteria?: string[];
  environment: string;
  confidence: string;
  status: string;
  tested: boolean;
  created_at?: string;
};

export type StepWarning = {
  skill_name: string;
  step_number: number;
  message: string;
};

/** Exact 200 response of POST /upload-video, also used by POST /teach-skill. */
export type UploadVideoResponse = {
  message: string;
  video_id: string;
  original_filename: string | null;
  frames_extracted: number;
  privacy_filter_applied?: boolean;
  privacy_regions_redacted?: number;
  analysis: LearningAnalysis;
  saved_skills: SavedSkill[];
  /** Steps CopyCat can't run as written (teach-time check). Advice, never blocking. */
  step_warnings?: StepWarning[];
  source?: "video" | "voice" | "text";
  description?: string;
};

/** Mirrors backend.models.execution.SkillParameter. */
export type SkillParameter = {
  name: string;
  value: unknown;
};

/** Mirrors backend.models.execution.ResolvedSkill. */
export type ResolvedSkill = {
  skill_id: string;
  skill_name: string;
  environment: string;
  parameters: SkillParameter[];
  match_confidence: string;
  reasoning: string;
};

/** One skill in a multi-skill resolution. */
export type ResolvedSkillItem = {
  skill_id: string;
  skill_name: string;
  environment: string;
  parameters: SkillParameter[];
  order: number;
  match_confidence: string;
};

/** Result of running one skill in a composition. */
export type SkillRunResult = {
  order: number;
  skill_id: string;
  skill_name: string;
  environment: string;
  success: boolean;
  message: string;
  execution_plan: ExecutionPlan;
  execution_result: ExecutionResult;
  execution_history?: Record<string, unknown> | null;
};

/** Mirrors backend.models.execution.ExecutionResult. */
export type ExecutionResult = {
  success: boolean;
  message: string;
  skill_id: string;
  details?: Record<string, unknown>;
};

/** Mirrors backend.models.execution.ExecutionPlanStep. */
export type ExecutionPlanStep = {
  step_number: number;
  action: string;
  description: string;
  parameters?: Record<string, unknown>;
};

/** Mirrors backend.models.execution.ExecutionPlan. */
export type ExecutionPlan = {
  skill_id: string;
  skill_name: string;
  environment: string;
  goal: string;
  parameters: SkillParameter[];
  steps: ExecutionPlanStep[];
};

/** Response of POST /skills/{id}/accept | reject and PUT /skills/{id}. */
export type SkillMutationResponse = {
  message: string;
  skill: SavedSkill;
};

/** Body for PUT /skills/{id} — mirrors backend.models.skill.EditSkillRequest. */
export type EditSkillPayload = {
  name?: string;
  description?: string;
  steps?: Record<string, unknown>[];
  environment?: string;
};

/** Response of POST /resolve-skill. */
export type ResolveSkillResponse = {
  message: string;
  command: string;
  resolved_skill: ResolvedSkill | null;
  resolved_skills: ResolvedSkillItem[];
  reasoning: string;
};

/** User-facing reply from POST /execute (Phase 1). */
export type UserReply = {
  text: string;
  speakable: string;
  modality: "text" | "voice";
};

/** Response of POST /execute. */
export type ExecuteResponse = {
  message: string;
  command: string;
  resolved_skill: ResolvedSkill | null;
  resolved_skills: ResolvedSkillItem[];
  reasoning: string;
  skill_runs: SkillRunResult[];
  execution_plan: ExecutionPlan | null;
  execution_result: ExecutionResult | null;
  execution_history?: Record<string, unknown> | null;
  /** Full UI message (mirrors execution_result.message on a normal run). */
  text: string;
  /** Short spoken sentence — null on text turns. */
  speakable: string | null;
  modality: "text" | "voice";
  /** base64 WAV of `speakable` — null on text turns or if TTS failed. */
  audio_b64: string | null;
  audio_mime: string | null;
};

/** Input to executeCommand — a bare string is the typed-command shorthand. */
export type ExecuteInput =
  | string
  | {
      command?: string;
      audio_b64?: string;
      audio_format?: string;
      modality?: "text" | "voice";
    };

/** Row from Supabase execution_history. */
export type ExecutionHistoryRecord = {
  id: string;
  command: string;
  skill_id: string;
  skill_name: string;
  environment: string;
  success: boolean;
  execution_plan: Record<string, unknown>;
  execution_result: Record<string, unknown>;
  created_at?: string;
};

/** HTTPException body from FastAPI: { detail: string }. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function messageFromErrorBody(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    // FastAPI validation errors: detail is an array of { loc, msg, ... }.
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item) =>
          item && typeof item === "object" && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : null,
        )
        .filter(Boolean);
      if (parts.length) return parts.join("; ");
    }
  }
  return `The request failed with status ${status}.`;
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;
  const token = await getAccessToken();
  try {
    response = await fetch(apiUrl(path), {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
    });
  } catch {
    throw new ApiError(
      0,
      "CopyCat couldn't reach the server. Make sure the backend is running, then try again.",
    );
  }

  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }

  if (!response.ok) {
    if (response.status === 401) {
      // Session expired or revoked: clear it and go back to sign-in.
      void signOutAndRedirect();
    }
    if (response.status === 503) {
      throw new ApiError(
        503,
        messageFromErrorBody(body, response.status) ||
          "CopyCat's analysis engine is temporarily unavailable. Please try again shortly.",
      );
    }
    throw new ApiError(
      response.status,
      messageFromErrorBody(body, response.status),
    );
  }

  return body as T;
}

export function getSkills(): Promise<SavedSkill[]> {
  return requestJson<SavedSkill[]>("/skills");
}

export function getSkill(skillId: string): Promise<SavedSkill> {
  return requestJson<SavedSkill>(`/skills/${skillId}`);
}

export function acceptSkill(skillId: string): Promise<SkillMutationResponse> {
  return requestJson<SkillMutationResponse>(`/skills/${skillId}/accept`, {
    method: "POST",
  });
}

export function rejectSkill(skillId: string): Promise<SkillMutationResponse> {
  return requestJson<SkillMutationResponse>(`/skills/${skillId}/reject`, {
    method: "POST",
  });
}

export function deleteSkill(skillId: string): Promise<void> {
  return requestJson<unknown>(`/skills/${skillId}`, { method: "DELETE" }).then(
    () => undefined,
  );
}

export function editSkill(
  skillId: string,
  payload: EditSkillPayload,
): Promise<SkillMutationResponse> {
  return requestJson<SkillMutationResponse>(`/skills/${skillId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function resolveSkill(command: string): Promise<ResolveSkillResponse> {
  return requestJson<ResolveSkillResponse>("/resolve-skill", {
    method: "POST",
    body: JSON.stringify({ command }),
  });
}

export function teachSkill(input: ExecuteInput): Promise<UploadVideoResponse> {
  const body =
    typeof input === "string"
      ? { command: input, modality: "text" as const }
      : { modality: "text" as const, ...input };

  return requestJson<UploadVideoResponse>("/teach-skill", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function executeCommand(input: ExecuteInput): Promise<ExecuteResponse> {
  const body =
    typeof input === "string"
      ? { command: input, modality: "text" as const }
      : { modality: "text" as const, ...input };

  return requestJson<ExecuteResponse>("/execute", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function getExecutionHistory(): Promise<ExecutionHistoryRecord[]> {
  return requestJson<ExecutionHistoryRecord[]>("/execution-history");
}

/** One step of a file run, as recorded in execution_result.details.steps. */
export type RunStep = {
  step_number: number;
  action: string;
  description?: string;
  success: boolean;
  /** True when CopyCat checked the result on disk after the step. */
  verified?: boolean;
  error?: string;
  undo?: unknown;
};

export type UndoOutcome = {
  ok: boolean;
  reason?: string;
  step_number?: number;
  action?: string;
};

/** What a history row says about steps, failure and undo (file runs only). */
export type RunDetails = {
  steps: RunStep[];
  failedStep: number | null;
  undoable: boolean;
  undone: UndoOutcome[] | null;
  /** Id of the run that picked this one up after a failure, if any. */
  resumedAs: string | null;
};

export function runDetails(item: ExecutionHistoryRecord): RunDetails {
  const result = item.execution_result as { details?: Record<string, unknown> } | null;
  const details = result?.details ?? {};
  return {
    steps: Array.isArray(details.steps) ? (details.steps as RunStep[]) : [],
    failedStep: typeof details.failed_step === "number" ? details.failed_step : null,
    undoable: details.undoable === true,
    undone: Array.isArray(details.undone) ? (details.undone as UndoOutcome[]) : null,
    resumedAs: typeof details.resumed_as === "string" ? details.resumed_as : null,
  };
}

export type UndoResponse = {
  undone: UndoOutcome[];
  fully_restored: boolean;
  execution_history: ExecutionHistoryRecord | null;
};

export type ResumeResponse = {
  execution_result: ExecutionResult;
  execution_history: ExecutionHistoryRecord;
};

export type RepairProposal = {
  skill_id: string;
  step_number: number;
  before: { description?: string; action?: string };
  after: { description?: string; action?: string };
  reason: string;
  /** The skill's full step list with the fix applied, ready to save. */
  steps: Record<string, unknown>[];
};

/** Suggest a fix for one step of the skill behind a failed run. Saves nothing. */
export function repairExecution(
  executionId: string,
  hint: string,
): Promise<{ proposal: RepairProposal | null; message: string }> {
  return requestJson(`/execution-history/${executionId}/repair`, {
    method: "POST",
    body: JSON.stringify({ hint }),
  });
}

/** Reverse a file run, newest step first. */
export function undoExecution(executionId: string): Promise<UndoResponse> {
  return requestJson<UndoResponse>(`/execution-history/${executionId}/undo`, {
    method: "POST",
  });
}

/** Re-run a failed file run from the step that failed. */
export function resumeExecution(executionId: string): Promise<ResumeResponse> {
  return requestJson<ResumeResponse>(`/execution-history/${executionId}/resume`, {
    method: "POST",
  });
}

/**
 * Upload a demonstration video with real progress reporting.
 *
 * XMLHttpRequest is used (instead of fetch) because it exposes upload
 * progress events, which the spec asks to surface when real progress data
 * is available. `onProgress` receives 0–100 when the total size is known;
 * when it is not, progress stays null and the UI shows an indeterminate
 * state instead of a fake percentage.
 */
export function uploadVideo(
  file: File,
  options: {
    onProgress?: (percent: number | null) => void;
    signal?: AbortSignal;
    privacyFilter?: boolean;
  } = {},
): Promise<UploadVideoResponse> {
  const { onProgress, signal, privacyFilter = true } = options;

  return getAccessToken().then(
    (token) =>
      new Promise<UploadVideoResponse>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl("/upload-video"));
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    const onAbort = () => xhr.abort();
    signal?.addEventListener("abort", onAbort);

    function cleanup() {
      signal?.removeEventListener("abort", onAbort);
    }

    xhr.upload.onprogress = (event) => {
      if (!onProgress) return;
      if (event.lengthComputable && event.total > 0) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      } else {
        onProgress(null);
      }
    };

    xhr.onload = () => {
      cleanup();

      let body: unknown = null;
      try {
        body = JSON.parse(xhr.responseText) as unknown;
      } catch {
        body = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        if (
          body &&
          typeof body === "object" &&
          "video_id" in body &&
          "analysis" in body
        ) {
          resolve(body as UploadVideoResponse);
        } else {
          reject(
            new ApiError(
              xhr.status,
              "The server responded with an unexpected format. Please try again.",
            ),
          );
        }
        return;
      }

      if (xhr.status === 503) {
        reject(
          new ApiError(
            503,
            messageFromErrorBody(body, xhr.status) ||
              "CopyCat's analysis engine is temporarily unavailable. Please try again shortly.",
          ),
        );
        return;
      }

      if (xhr.status === 401) void signOutAndRedirect();
      reject(new ApiError(xhr.status, messageFromErrorBody(body, xhr.status)));
    };

    xhr.onerror = () => {
      cleanup();
      reject(
        new ApiError(
          0,
          "CopyCat couldn't reach the server. Make sure the backend is running, then try again.",
        ),
      );
    };

    xhr.onabort = () => {
      cleanup();
      reject(new DOMException("Upload cancelled.", "AbortError"));
    };

    const formData = new FormData();
    formData.append("file", file, file.name);
    formData.append("privacy_filter", privacyFilter ? "true" : "false");
    xhr.send(formData);
      }),
  );
}

/**
 * Back-compat alias: an earlier revision of this file exported a second,
 * duplicate client where the execution-history row type was named
 * `ExecutionHistoryItem`. Kept as an alias so existing imports keep working.
 */
export type ExecutionHistoryItem = ExecutionHistoryRecord;

/** GET/PUT /settings/workspace — folder CopyCat may use for file operations. */
export type WorkspaceSetting = { path: string; exists: boolean };

export function getWorkspaceSetting(): Promise<WorkspaceSetting> {
  return requestJson<WorkspaceSetting>("/settings/workspace");
}

export function setWorkspaceSetting(path: string): Promise<WorkspaceSetting> {
  return requestJson<WorkspaceSetting>("/settings/workspace", {
    method: "PUT",
    body: JSON.stringify({ path }),
  });
}

/** Bring-your-own-key AI providers (GET/POST/DELETE /settings/providers). Keys are never returned. */
export type AiProvider = {
  id: string;
  kind: string;
  label: string;
  model: string;
  base_url: string;
  key_hint: string;
  source: "saved" | "env";
  primary: boolean;
  warnings: string[];
};

export type ProviderPreset = {
  kind: string;
  label: string;
  default_model: string;
  needs_key: boolean;
  needs_base_url: boolean;
  note: string;
};

export type ProvidersResponse = { providers: AiProvider[]; presets: ProviderPreset[] };

export function getProviders(): Promise<ProvidersResponse> {
  return requestJson<ProvidersResponse>("/settings/providers");
}

export function addProvider(input: {
  kind: string;
  model: string;
  api_key: string;
  base_url: string;
}): Promise<ProvidersResponse> {
  return requestJson<ProvidersResponse>("/settings/providers", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function makeProviderPrimary(id: string): Promise<ProvidersResponse> {
  return requestJson<ProvidersResponse>(`/settings/providers/${id}/primary`, { method: "POST" });
}

export function removeProvider(id: string): Promise<ProvidersResponse> {
  return requestJson<ProvidersResponse>(`/settings/providers/${id}`, { method: "DELETE" });
}


// --- Chat & memory --------------------------------------------------------

export type Chat = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type ChatMessage = {
  id: string;
  chat_id: string;
  role: "user" | "assistant";
  content: string;
  speakable: string | null;
  modality: "text" | "voice";
  created_at: string;
  /** Assistant messages: what ran, so a bubble can be redrawn after reload. */
  meta?: {
    success?: boolean | null;
    skills?: { name: string; environment: string }[];
    /** History rows behind this reply, for steps, undo and resume. */
    runs?: { id: string; environment: string }[];
  };
};

/** POST /chats/{id}/message: the usual /execute payload plus the saved rows. */
export type SendChatResponse = ExecuteResponse & {
  chat: Chat;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
};

export function listChats(): Promise<Chat[]> {
  return requestJson<Chat[]>("/chats");
}

export function createChat(): Promise<Chat> {
  return requestJson<Chat>("/chats", { method: "POST", body: "{}" });
}

export function deleteChat(chatId: string): Promise<void> {
  return requestJson<unknown>(`/chats/${chatId}`, { method: "DELETE" }).then(
    () => undefined,
  );
}

export function getChatMessages(chatId: string): Promise<ChatMessage[]> {
  return requestJson<ChatMessage[]>(`/chats/${chatId}/messages`);
}

/** One step of a plan CopyCat has made but not run yet. */
export type PlanPreviewStep = {
  step_number: number;
  action: string;
  description: string;
  parameters: Record<string, unknown>;
  /** True when the step changes files (false for read-only checks). */
  changes: boolean;
};

export type PlanPreviewItem = {
  skill_id: string;
  skill_name: string;
  environment: string;
  goal: string;
  changes_files: boolean;
  /** Browser runs: the sites the run may open, and what is worth knowing first. */
  sites?: string[];
  notes?: string[];
  success_criteria?: string[];
  includes_delete: boolean;
  steps: PlanPreviewStep[];
  /** Best-effort problems found without touching anything, e.g. a missing file. */
  warnings: { step_number: number; message: string }[];
};

/** POST /chats/{id}/message with preview: a plan waiting for the user's go-ahead. */
export type PlanPreviewResponse = {
  needs_confirmation: true;
  token: string;
  expires_in: number;
  command: string;
  preview: { reasoning: string; plans: PlanPreviewItem[] };
};

export function isPlanPreview(
  response: SendChatResponse | PlanPreviewResponse,
): response is PlanPreviewResponse {
  return (response as PlanPreviewResponse).needs_confirmation === true;
}

/**
 * Send a chat message. With `preview`, a plan that changes files comes back as
 * a PlanPreviewResponse instead of running; anything else runs as usual.
 */
export function sendChatMessage(
  chatId: string,
  input: ExecuteInput,
  options: { preview?: boolean } = {},
): Promise<SendChatResponse | PlanPreviewResponse> {
  const body =
    typeof input === "string"
      ? { command: input, modality: "text" as const }
      : { modality: "text" as const, ...input };

  return requestJson<SendChatResponse | PlanPreviewResponse>(
    `/chats/${chatId}/message`,
    {
      method: "POST",
      body: JSON.stringify({ ...body, preview: options.preview === true }),
    },
  );
}

/** Run exactly the plan the user was shown. */
export function confirmChatRun(
  chatId: string,
  token: string,
): Promise<SendChatResponse> {
  return requestJson<SendChatResponse>(`/chats/${chatId}/confirm`, {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

/** Drop a plan the user decided not to run. */
export function cancelChatRun(chatId: string, token: string): Promise<void> {
  return requestJson<unknown>(`/chats/${chatId}/pending/${token}`, {
    method: "DELETE",
  }).then(() => undefined);
}

/** One execution-history row. */
export function getExecution(executionId: string): Promise<ExecutionHistoryRecord> {
  return requestJson<ExecutionHistoryRecord>(`/execution-history/${executionId}`);
}

/** One thing CopyCat remembers about the user. */
export type MemoryFact = { id: string; text: string; created_at?: string };

export function getMemory(): Promise<{ facts: MemoryFact[] }> {
  return requestJson<{ facts: MemoryFact[] }>("/memory");
}

export function forgetFact(id: string): Promise<{ facts: MemoryFact[] }> {
  return requestJson<{ facts: MemoryFact[] }>(`/memory/${id}`, {
    method: "DELETE",
  });
}

export function forgetAllMemory(): Promise<{ facts: MemoryFact[] }> {
  return requestJson<{ facts: MemoryFact[] }>("/memory", { method: "DELETE" });
}
