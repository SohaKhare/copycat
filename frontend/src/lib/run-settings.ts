const CONFIRM_KEY = "copycat-confirm-changes";

/** Default: ask before CopyCat changes files. Stored per browser. */
export function getConfirmChanges(): boolean {
  if (typeof window === "undefined") return true;
  try {
    return localStorage.getItem(CONFIRM_KEY) !== "false";
  } catch {
    return true;
  }
}

export function setConfirmChanges(enabled: boolean): void {
  try {
    localStorage.setItem(CONFIRM_KEY, String(enabled));
  } catch {
    /* storage unavailable: the default (ask first) stays in effect */
  }
}

export const CONFIRM_CHANGES_LABEL = "Ask before changing files";

export const CONFIRM_CHANGES_DESCRIPTION =
  "Before CopyCat moves, renames, copies, zips or deletes anything, it shows the steps it plans to take and waits for you to press Run. Read-only requests and browser tasks run straight away.";
