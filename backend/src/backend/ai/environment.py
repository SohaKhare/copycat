"""OS-aware environment choices for the teach prompts."""

from backend.executors.system import get_current_environment


def desktop_environment() -> str | None:
    """The OS-native skill environment for this machine, or None if unsupported."""

    current = get_current_environment()
    return current if current in ("windows", "macos") else None


def environment_choices() -> tuple[str, str]:
    """
    (allowed values for the JSON schema, prompt text describing the choices),
    tailored to the machine CopyCat is running on so desktop skills are taught
    with the environment the local executor can actually run.
    """

    desktop = desktop_environment()

    if desktop is None:
        return (
            "browser",
            "Choose exactly one environment:\n\n- browser — any website or "
            "web-app task (Gmail, Drive, dashboards). Desktop file operations "
            "are not supported on this machine, so always use browser.",
        )

    label = "macOS" if desktop == "macos" else "Windows"
    return (
        f"browser | {desktop}",
        "Choose exactly one environment:\n\n"
        "- browser — any website or web-app task (Gmail, Drive, ChatGPT, "
        "dashboards, anything reachable through a browser).\n"
        f"- {desktop} — {label} desktop and file operations. This machine "
        f"runs {label}, so use exactly \"{desktop}\" for local file work.",
    )


def normalize_environment(result: dict) -> dict:
    """
    Safety net for the model's answer: lower-case it and map any OS-native
    value ("windows"/"macos"/"desktop"/...) to this machine's environment, so a
    skill is never saved with an environment the local executor rejects.
    """

    desktop = desktop_environment()

    for skill in result.get("candidate_skills", []):
        value = str(skill.get("environment", "")).strip().lower()
        if value in ("windows", "macos", "mac", "darwin", "desktop", "linux"):
            value = desktop or "browser"
        skill["environment"] = value or "browser"

    return result

