const CONFIRM_KEY = "copycat-confirm-changes";

/** Default: ask before CopyCat changes files or crosses between sites. Stored per browser. */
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

export const CONFIRM_CHANGES_LABEL = "Ask before changing files or crossing sites";

export const CONFIRM_CHANGES_DESCRIPTION =
  "Before CopyCat moves, renames, copies, zips or deletes anything, it shows the steps it plans to take and waits for you to press Run. For browser tasks it asks only when a run moves content between sites or may send, post or delete something online. Read-only requests run straight away.";
