import asyncio
import base64
import os
from asyncio import to_thread
from pathlib import Path
from uuid import uuid4

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from google.genai.errors import ClientError, ServerError

from backend.auth import User, current_user
from backend.executors.fileops import purge_trash
from backend.logging_setup import log
from backend import pending_runs
from backend.ai import plan_preview
from backend.voice.command_bridge import (
    PreviewOutcome,
    preview_command,
    run_command,
    run_planned,
)
from backend.voice.live_agent import VoiceSession

from backend.ai.gemini import analyze_description, analyze_frames, test_gemini
from backend.ai.skill_check import repair_skills
from backend.ai.repair import NoRepair, propose_repair
from backend.ai import chat_memory
from backend.ai.skill_resolver import resolve_skills
from backend.ai.voice import (
    summarize_for_speech,
    synthesize_speech,
    transcribe_command,
)

from backend.models.execution import ConfirmRequest, ExecuteRequest
from backend.models.skill import EditSkillRequest, Skill

from backend.storage.skills import (
    create_skill,
    delete_skill,
    get_accepted_skills,
    get_skill,
    get_skills,
    update_skill,
)

from backend.video.processor import extract_frames
from backend.video.privacy import apply_privacy_filter

from backend.storage import chats as chat_store
from backend.storage import profile as profile_store
from backend.storage.execution_history import (
    get_execution,
    get_execution_history,
    save_execution,
    update_execution_result,
)
from backend.executors import fileops
from backend.executors.router import execute_plan
from backend.models.execution import ExecutionPlan
from backend.executors.browser import prewarm_browser_session
from backend.env_config import get_cors_allowed_origins
from backend.ai.llm import LLMUnavailableError
from backend.ai.providers import (
    ProviderError,
    add_provider,
    build_provider,
    get_providers,
    make_primary,
    preset_view,
    public_view,
    remove_provider,
)
from backend.workspace import WorkspaceError, get_workspace, set_workspace
from pydantic import BaseModel


app = FastAPI(
    title="CopyCat API",
    description="Teach AI by showing.",
    version="0.3.0",
    # Every route needs a signed-in user unless it is in auth.PUBLIC_PATHS.
    # New endpoints are therefore protected by default.
    dependencies=[Depends(current_user)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

FRAMES_DIR = Path("frames")
FRAMES_DIR.mkdir(exist_ok=True)

_voice_session: VoiceSession | None = None
_voice_task: asyncio.Task | None = None

log.info("CopyCat API starting up")


@app.exception_handler(HTTPException)
async def _log_http_exception(request: Request, exc: HTTPException):
    level = log.warning if exc.status_code < 500 else log.error
    level(
        "%s %s -> %s: %s",
        request.method,
        request.url.path,
        exc.status_code,
        exc.detail,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(LLMUnavailableError)
async def _llm_unavailable(request: Request, exc: LLMUnavailableError):
    log.error("%s %s -> %s: %s", request.method, request.url.path, exc.status, exc)
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def _log_unhandled_exception(request: Request, exc: Exception):
    log.exception(
        "UNHANDLED exception on %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error - see log.txt."},
    )


@app.on_event("startup")
async def startup_purge_trash() -> None:
    try:
        removed = await to_thread(purge_trash)
    except Exception:  # housekeeping must never stop the API from starting
        log.exception("trash purge failed")
        return
    if removed:
        log.info("purged %d expired item(s) from the workspace trash", removed)


@app.on_event("startup")
async def startup_prewarm_browser() -> None:
    prewarm_enabled = os.getenv("BROWSER_PREWARM", "").lower() == "true"
    log.info("browser prewarm=%s (set BROWSER_PREWARM=true to skip first MCP cold start)", prewarm_enabled)
    if prewarm_enabled:
        await to_thread(prewarm_browser_session)


@app.get("/")
def root():
    return {
        "message": "CopyCat backend is running!"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


def _parse_privacy_filter_flag(value: str) -> bool:
    return value.strip().lower() not in ("false", "0", "no", "off")


@app.post("/upload-video")
async def upload_video(
    file: UploadFile = File(...),
    privacy_filter: str = Form(default="true"),
    user: User = Depends(current_user),
):

    if not file.content_type or not file.content_type.startswith("video/"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a valid video file.",
        )

    file_extension = Path(file.filename).suffix

    video_id = str(uuid4())

    unique_filename = f"{video_id}{file_extension}"

    file_path = UPLOAD_DIR / unique_filename

    with file_path.open("wb") as buffer:
        contents = await file.read()
        buffer.write(contents)

    video_frames_dir = FRAMES_DIR / video_id

    privacy_filter_enabled = _parse_privacy_filter_flag(privacy_filter)

    log.info(
        "/upload-video %s (%s bytes, privacy_filter=%s)",
        file.filename,
        len(contents),
        privacy_filter_enabled,
    )

    try:
        frames = await to_thread(
            extract_frames,
            video_path=file_path,
            output_dir=video_frames_dir,
            interval_seconds=1.0,
        )

        frames, privacy_result = await to_thread(
            apply_privacy_filter,
            frames,
            enabled=privacy_filter_enabled,
        )

        analysis = await to_thread(analyze_frames, frames)
        step_warnings = await to_thread(repair_skills, analysis.candidate_skills)

        saved_skills = []

        for candidate_skill in analysis.candidate_skills:

            steps = [
                step.model_dump()
                for step in candidate_skill.steps
            ]

            skill = Skill(
                name=candidate_skill.name,
                description=candidate_skill.description,
                steps=steps,
                success_criteria=candidate_skill.success_criteria,
                environment=candidate_skill.environment,
                confidence=candidate_skill.confidence,
                status="pending",
                tested=False,
            )

            created_skill = create_skill(skill, user_id=user.id)

            saved_skills.append(created_skill)

    except ValueError as error:
        log.warning("/upload-video rejected %s: %s", file.filename, error)
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except ServerError:
        log.error("/upload-video: Gemini unavailable", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail=(
                "Gemini is temporarily unavailable. "
                "Please try again later."
            ),
        )

    except LLMUnavailableError:
        raise

    except Exception:
        log.exception("/upload-video crashed for %s", file.filename)
        raise HTTPException(
            status_code=500,
            detail="Video processing failed unexpectedly - see log.txt.",
        )

    log.info(
        "/upload-video OK %s -> %d frame(s), %d candidate skill(s)",
        file.filename,
        len(frames),
        len(saved_skills),
    )

    return {
        "message": "Video analyzed and candidate skill saved successfully!",
        "video_id": video_id,
        "original_filename": file.filename,
        "frames_extracted": len(frames),
        "privacy_filter_applied": privacy_result.applied,
        "privacy_regions_redacted": privacy_result.regions_redacted,
        "analysis": analysis,
        "saved_skills": saved_skills,
        "step_warnings": step_warnings,
    }


def _persist_candidate_skills(analysis, user_id: str | None) -> list:
    saved_skills = []
    for candidate_skill in analysis.candidate_skills:
        skill = Skill(
            name=candidate_skill.name,
            description=candidate_skill.description,
            steps=[step.model_dump() for step in candidate_skill.steps],
            success_criteria=candidate_skill.success_criteria,
            environment=candidate_skill.environment,
            confidence=candidate_skill.confidence,
            status="pending",
            tested=False,
        )
        saved_skills.append(create_skill(skill, user_id=user_id))
    return saved_skills


@app.post("/teach-skill")
def teach_skill_from_description(
    request: ExecuteRequest,
    user: User = Depends(current_user),
):
    """Create a pending skill from a spoken or typed workflow description."""

    if request.audio_b64:
        try:
            audio = base64.b64decode(request.audio_b64)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="audio_b64 is not valid base64.",
            )
        try:
            description = transcribe_command(
                audio,
                f"audio/{request.audio_format}",
            )
        except ClientError as error:
            if error.code == 429:
                log.warning("/teach-skill transcription: quota/rate limit hit")
                raise HTTPException(status_code=429, detail=_QUOTA_MESSAGE)
            log.exception("/teach-skill transcription: client error")
            raise HTTPException(
                status_code=400,
                detail="Could not transcribe the audio.",
            )
        except ServerError:
            log.error("/teach-skill transcription: Gemini unavailable", exc_info=True)
            raise HTTPException(
                status_code=503,
                detail=(
                    "Gemini is temporarily unavailable. "
                    "Please try again later."
                ),
            )
        except LLMUnavailableError:
            raise

        except Exception:
            log.exception("/teach-skill transcription failed")
            raise HTTPException(
                status_code=400,
                detail="Could not transcribe the audio.",
            )
    else:
        description = request.command

    if not description or not description.strip():
        raise HTTPException(
            status_code=400,
            detail="Could not make out a workflow description.",
        )

    description = description.strip()
    log.info("/teach-skill [%s] description=%r", request.modality, description)

    try:
        analysis = analyze_description(description)
        step_warnings = repair_skills(analysis.candidate_skills)
        saved_skills = _persist_candidate_skills(analysis, user.id)
    except ValueError as error:
        log.warning("/teach-skill rejected: %s", error)
        raise HTTPException(status_code=400, detail=str(error))
    except ServerError:
        log.error("/teach-skill: Gemini unavailable", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail=(
                "Gemini is temporarily unavailable. "
                "Please try again later."
            ),
        )
    except LLMUnavailableError:
        raise

    except Exception:
        log.exception("/teach-skill crashed for description=%r", description)
        raise HTTPException(
            status_code=500,
            detail="Could not turn that description into a skill - see log.txt.",
        )

    log.info(
        "/teach-skill OK -> %d candidate skill(s) from %s",
        len(saved_skills),
        request.modality,
    )

    return {
        "message": "Workflow description turned into a candidate skill.",
        "video_id": "",
        "original_filename": None,
        "frames_extracted": 0,
        "source": "voice" if request.modality == "voice" else "text",
        "description": description,
        "privacy_filter_applied": False,
        "privacy_regions_redacted": 0,
        "analysis": analysis,
        "saved_skills": saved_skills,
        "step_warnings": step_warnings,
    }


@app.get("/skills")
def get_all_skills(user: User = Depends(current_user)):
    return get_skills(user_id=user.id)


@app.get("/skills/{skill_id}")
def get_skill_by_id(skill_id: str, user: User = Depends(current_user)):

    skill = get_skill(skill_id, user_id=user.id)

    if skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    return skill


@app.post("/skills/{skill_id}/accept")
def accept_skill(skill_id: str, user: User = Depends(current_user)):

    skill = update_skill(
        skill_id,
        {
            "status": "accepted"
        },
        user_id=user.id,
    )

    if skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    return {
        "message": "Skill accepted successfully",
        "skill": skill,
    }


@app.post("/skills/{skill_id}/reject")
def reject_skill(skill_id: str, user: User = Depends(current_user)):

    skill = update_skill(
        skill_id,
        {
            "status": "rejected"
        },
        user_id=user.id,
    )

    if skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    return {
        "message": "Skill rejected successfully",
        "skill": skill,
    }


@app.put("/skills/{skill_id}")
def edit_skill(
    skill_id: str,
    updated_data: EditSkillRequest,
    user: User = Depends(current_user),
):

    existing_skill = get_skill(skill_id, user_id=user.id)

    if existing_skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    update_data = updated_data.model_dump(
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update data provided",
        )

    skill = update_skill(
        skill_id,
        update_data,
        user_id=user.id,
    )

    return {
        "message": "Skill updated successfully",
        "skill": skill,
    }


@app.post("/skills/{skill_id}/tested")
def mark_skill_tested(skill_id: str, user: User = Depends(current_user)):

    skill = update_skill(
        skill_id,
        {
            "tested": True
        },
        user_id=user.id,
    )

    if skill is None:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    return {
        "message": "Skill marked as tested",
        "skill": skill,
    }


@app.delete("/skills/{skill_id}")
def remove_skill(skill_id: str, user: User = Depends(current_user)):

    deleted = delete_skill(skill_id, user_id=user.id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Skill not found",
        )

    return {
        "message": "Skill deleted successfully",
        "skill_id": skill_id,
    }


@app.post("/resolve-skill")
def resolve_user_skill(
    request: ExecuteRequest,
    user: User = Depends(current_user),
):

    accepted_skills = get_accepted_skills(user_id=user.id)

    if not accepted_skills:
        raise HTTPException(
            status_code=404,
            detail="No accepted skills found.",
        )

    if not request.command:
        raise HTTPException(
            status_code=400,
            detail="Provide a text command for skill resolution.",
        )

    try:
        resolution = resolve_skills(
            command=request.command,
            skills=accepted_skills,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except ServerError:
        raise HTTPException(
            status_code=503,
            detail=(
                "Gemini is temporarily unavailable. "
                "Please try again later."
            ),
        )

    if resolution is None or not resolution.skills:
        return {
            "message": "No matching learned skill found.",
            "command": request.command,
            "resolved_skill": None,
            "resolved_skills": [],
            "reasoning": "",
        }

    first_skill = resolution.skills[0].to_resolved_skill(
        reasoning=resolution.reasoning
    )

    return {
        "message": "Matching skill found successfully.",
        "command": request.command,
        "resolved_skill": first_skill,
        "resolved_skills": resolution.skills,
        "reasoning": resolution.reasoning,
    }


_QUOTA_MESSAGE = (
    "Gemini's rate limit / free-tier quota is exhausted right now. "
    "Wait ~30 seconds and try again, or add a second GEMINI_API_KEY_2 in .env."
)


def _voice_fields(
    text: str,
    modality: str,
    speakable: str | None = None,
) -> dict:
    """
    Build the text/speakable/audio part of an /execute reply.

    Only voice turns get a spoken reply ("speak only on voice turns"). A TTS
    failure degrades to text - it never fails the command.
    """

    if modality != "voice":
        return {
            "text": text,
            "speakable": None,
            "modality": modality,
            "audio_b64": None,
            "audio_mime": None,
        }

    try:
        speakable_text = speakable or summarize_for_speech(text)
        wav_bytes, audio_mime = synthesize_speech(speakable_text)

        return {
            "text": text,
            "speakable": speakable_text,
            "modality": modality,
            "audio_b64": base64.b64encode(wav_bytes).decode(),
            "audio_mime": audio_mime,
        }

    except Exception:
        log.exception("voice reply (speakable/TTS) failed; returning text only")
        return {
            "text": text,
            "speakable": (speakable or text)[:200],
            "modality": modality,
            "audio_b64": None,
            "audio_mime": None,
        }


def _transcribe_request(request: ExecuteRequest) -> str:
    """The command text of a request: typed as-is, or transcribed from audio."""

    if request.audio_b64:
        try:
            audio = base64.b64decode(request.audio_b64)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="audio_b64 is not valid base64.",
            )

        try:
            command = transcribe_command(
                audio,
                f"audio/{request.audio_format}",
            )
        except ClientError as error:
            if error.code == 429:
                log.warning("/execute transcription: quota/rate limit hit")
                raise HTTPException(
                    status_code=429,
                    detail=_QUOTA_MESSAGE,
                )
            log.exception("/execute transcription: client error")
            raise HTTPException(
                status_code=400,
                detail="Could not transcribe the audio.",
            )
        except ServerError:
            log.error("/execute transcription: Gemini unavailable", exc_info=True)
            raise HTTPException(
                status_code=503,
                detail=(
                    "Gemini is temporarily unavailable. "
                    "Please try again later."
                ),
            )
        except LLMUnavailableError:
            raise

        except Exception:
            log.exception(
                "/execute transcription failed (audio_format=%s)",
                request.audio_format,
            )
            raise HTTPException(
                status_code=400,
                detail="Could not transcribe the audio.",
            )
    else:
        command = request.command

    if not command:
        raise HTTPException(
            status_code=400,
            detail="Could not make out a command.",
        )

    return command


def _execute_command(
    command: str,
    modality: str,
    user: User,
    context: str = "",
    *,
    chat_id: str | None = None,
    preview: bool = False,
    pending: "pending_runs.PendingRun | None" = None,
) -> dict:
    """Resolve -> plan -> execute `command` for `user`; returns the /execute payload.

    With `preview=True` (chat only), a plan that changes files is not run: it is
    held and `{"needs_confirmation": True, ...}` is returned instead. Passing a
    confirmed `pending` run executes exactly that plan.
    """

    log.info("/execute [%s] command=%r", modality, command)

    accepted_skills = get_accepted_skills(user_id=user.id)

    if not accepted_skills:
        raise HTTPException(
            status_code=404,
            detail="No accepted skills found.",
        )

    try:
        if pending is not None:
            pipeline_result = run_planned(
                command=pending.command,
                modality=pending.modality,
                user_id=user.id,
                resolution=pending.resolution,
                planned=pending.planned,
            )
        elif preview:
            outcome = preview_command(
                command=command,
                modality=modality,
                user_id=user.id,
                context=context,
            )
            if isinstance(outcome, PreviewOutcome):
                held = pending_runs.put(
                    user_id=user.id,
                    chat_id=chat_id or "",
                    command=command,
                    modality=modality,
                    resolution=outcome.resolution,
                    planned=outcome.planned,
                )
                return {
                    "needs_confirmation": True,
                    "token": held.token,
                    "expires_in": pending_runs.TTL_SECONDS,
                    "command": command,
                    "preview": {
                        "reasoning": outcome.resolution.reasoning,
                        "plans": [plan_preview.describe(p) for p in outcome.plans],
                    },
                }
            pipeline_result = outcome
        else:
            pipeline_result = run_command(
                command=command,
                modality=modality,
                user_id=user.id,
                context=context,
            )

    except HTTPException:
        raise

    except ClientError as error:
        if getattr(error, "code", None) == 429:
            log.warning("/execute: quota/rate limit hit (command=%r)", command)
            raise HTTPException(status_code=429, detail=_QUOTA_MESSAGE)
        log.exception("/execute: Gemini client error (command=%r)", command)
        raise HTTPException(status_code=400, detail=str(error))

    except ValueError as error:
        log.warning(
            "/execute plan/exec ValueError for command=%r: %s", command, error
        )
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except ServerError:
        log.error(
            "/execute plan/exec: Gemini unavailable (command=%r)",
            command,
            exc_info=True,
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "Gemini is temporarily unavailable. "
                "Please try again later."
            ),
        )

    except LLMUnavailableError:
        raise

    except Exception:
        log.exception("/execute plan/exec crashed for command=%r", command)
        raise HTTPException(
            status_code=500,
            detail="Execution failed unexpectedly - see log.txt.",
        )

    reply = pipeline_result.reply
    voice_payload = _voice_fields(
        reply.text,
        modality,
        speakable=reply.speakable,
    )

    if pipeline_result.resolved_skill is None:
        log.warning("/execute NO MATCH for command=%r", command)
    elif pipeline_result.execution_result and pipeline_result.execution_result.success:
        log.info(
            "/execute PASS skill=%r command=%r",
            pipeline_result.resolved_skill.skill_name,
            command,
        )
    elif pipeline_result.resolved_skill is not None:
        log.warning(
            "/execute FAIL skill=%r command=%r",
            pipeline_result.resolved_skill.skill_name,
            command,
        )

    return {
        "message": "Command processed.",
        "command": command,
        "resolved_skill": pipeline_result.resolved_skill,
        "resolved_skills": pipeline_result.resolved_skills,
        "reasoning": pipeline_result.reasoning,
        "skill_runs": pipeline_result.skill_runs,
        "execution_plan": pipeline_result.execution_plan,
        "execution_result": pipeline_result.execution_result,
        "execution_history": pipeline_result.execution_history,
        "reply": reply,
        "stopped_at_order": pipeline_result.stopped_at_order,
        **voice_payload,
    }


@app.post("/execute")
def execute_user_command(
    request: ExecuteRequest,
    user: User = Depends(current_user),
):
    command = _transcribe_request(request)
    return _execute_command(command, request.modality, user)


@app.get("/execution-history")
def get_all_execution_history(user: User = Depends(current_user)):
    return get_execution_history(user_id=user.id)


@app.get("/execution-history/{execution_id}")
def get_execution_history_item(
    execution_id: str,
    user: User = Depends(current_user),
):
    execution = get_execution(
        execution_id,
        user_id=user.id,
    )

    if execution is None:
        raise HTTPException(
            status_code=404,
            detail="Execution record not found.",
        )

    return execution


def _file_run_or_error(execution_id: str, user: User) -> dict:
    """A user's own execution record, which must be a file run (not browser)."""

    execution = get_execution(execution_id, user_id=user.id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution record not found.")
    if (execution.get("environment") or "").lower() == "browser":
        raise HTTPException(
            status_code=400,
            detail="Undo and resume are only available for file runs, not browser runs.",
        )
    return execution


@app.post("/execution-history/{execution_id}/undo")
def undo_execution(
    execution_id: str,
    user: User = Depends(current_user),
):
    """Reverse a file run: newest step first, skipping anything that has changed."""

    execution = _file_run_or_error(execution_id, user)
    result = dict(execution.get("execution_result") or {})
    details = dict(result.get("details") or {})

    if details.get("undone") is not None:
        raise HTTPException(status_code=409, detail="This run has already been undone.")

    outcomes = fileops.undo_steps(details.get("steps") or [])
    if not outcomes:
        raise HTTPException(status_code=400, detail="Nothing in this run can be undone.")

    details["undone"] = outcomes
    result["details"] = details
    updated = update_execution_result(execution_id, result, user_id=user.id)

    return {
        "undone": outcomes,
        "fully_restored": all(o["ok"] for o in outcomes),
        "execution_history": updated,
    }


@app.post("/execution-history/{execution_id}/resume")
def resume_execution(
    execution_id: str,
    user: User = Depends(current_user),
):
    """Re-run a failed file run from the step that failed, keeping earlier work."""

    execution = _file_run_or_error(execution_id, user)
    details = (execution.get("execution_result") or {}).get("details") or {}
    failed_step = details.get("failed_step")

    if execution.get("success") or failed_step is None:
        raise HTTPException(status_code=400, detail="This run did not fail part-way.")
    if details.get("undone") is not None:
        raise HTTPException(status_code=409, detail="This run was undone, so it cannot be resumed.")
    if details.get("resumed_as"):
        raise HTTPException(status_code=409, detail="This run was already resumed.")

    plan = ExecutionPlan(**execution["execution_plan"])
    plan = plan.model_copy(
        update={"steps": [s for s in plan.steps if s.step_number >= failed_step]}
    )

    result = execute_plan(plan)
    saved = save_execution(
        command=f"{execution['command']} (resumed from step {failed_step})",
        skill_id=execution["skill_id"],
        skill_name=execution["skill_name"],
        environment=execution["environment"],
        success=result.success,
        execution_plan=plan.model_dump(),
        execution_result=result.model_dump(),
        user_id=user.id,
    )

    # Mark the original so it is not offered for resuming a second time.
    original = dict(execution.get("execution_result") or {})
    original["details"] = {**details, "resumed_as": saved["id"]}
    update_execution_result(execution_id, original, user_id=user.id)

    return {"execution_result": result, "execution_history": saved}


class RepairRequest(BaseModel):
    hint: str = ""


@app.post("/execution-history/{execution_id}/repair")
def repair_execution(
    execution_id: str,
    request: RepairRequest,
    user: User = Depends(current_user),
):
    """Suggest a fix for one step of the skill behind a failed run. Saves nothing."""

    execution = get_execution(execution_id, user_id=user.id)
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution record not found.")
    if execution.get("success"):
        raise HTTPException(status_code=400, detail="This run didn't fail.")
    if " -> " in (execution.get("skill_name") or ""):
        raise HTTPException(
            status_code=400,
            detail="This run combined several skills. Fix them one at a time in Skills.",
        )
    skill = get_skill(execution.get("skill_id"), user_id=user.id)
    if skill is None:
        raise HTTPException(status_code=404, detail="The skill behind this run no longer exists.")

    try:
        proposal = propose_repair(skill, execution, request.hint[:500])
    except NoRepair as error:
        return {"proposal": None, "message": str(error)}
    except ClientError as error:
        if getattr(error, "code", None) == 429:
            raise HTTPException(status_code=429, detail=_QUOTA_MESSAGE)
        log.exception("repair: Gemini client error")
        raise HTTPException(status_code=400, detail="Could not suggest a fix.")
    except ServerError:
        log.error("repair: Gemini unavailable", exc_info=True)
        raise HTTPException(status_code=503, detail="Gemini is temporarily unavailable.")

    return {"proposal": {**proposal, "skill_id": skill["id"]}, "message": ""}


class CreateChatRequest(BaseModel):
    title: str | None = None


def _chat_or_404(chat_id: str, user: User) -> dict:
    chat = chat_store.get_chat(chat_id, user_id=user.id)
    if chat is None:
        raise HTTPException(status_code=404, detail="Chat not found.")
    return chat


@app.get("/chats")
def list_user_chats(user: User = Depends(current_user)):
    return chat_store.list_chats(user_id=user.id)


@app.post("/chats")
def create_user_chat(
    body: CreateChatRequest | None = None,
    user: User = Depends(current_user),
):
    title = ((body.title if body else None) or "").strip()[:80]
    return chat_store.create_chat(
        user_id=user.id,
        title=title or chat_store.DEFAULT_TITLE,
    )


@app.delete("/chats/{chat_id}")
def delete_user_chat(chat_id: str, user: User = Depends(current_user)):
    if not chat_store.delete_chat(chat_id, user_id=user.id):
        raise HTTPException(status_code=404, detail="Chat not found.")
    return {"message": "Chat deleted.", "chat_id": chat_id}


@app.get("/chats/{chat_id}/messages")
def get_chat_messages(chat_id: str, user: User = Depends(current_user)):
    _chat_or_404(chat_id, user)
    return chat_store.list_messages(chat_id, user_id=user.id)


def _run_summary(payload: dict) -> tuple[bool | None, list[dict]]:
    """(success, skills that ran) for an /execute payload, for the chat bubble."""

    result = payload.get("execution_result")
    runs = payload.get("skill_runs") or []
    if result is not None:
        success: bool | None = bool(result.success)
    elif runs:
        success = all(run.success for run in runs)
    else:
        success = None
    skills = [
        {"name": item.skill_name, "environment": item.environment}
        for item in (payload.get("resolved_skills") or [])
    ]
    return success, skills


@app.post("/chats/{chat_id}/message")
def send_chat_message(
    chat_id: str,
    request: ExecuteRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(current_user),
):
    """Run a command inside a chat.

    The recent messages, the chat summary and the user's remembered facts are
    given to the skill resolver so follow-ups ("do the same for the other
    one") work. Nothing is saved if the run raises, so a failed request leaves
    no orphan user message and can simply be retried.
    """

    chat = _chat_or_404(chat_id, user)
    history = chat_store.list_messages(chat_id, user_id=user.id)
    summarized = int(chat.get("summarized_count") or 0)

    command = _transcribe_request(request)
    context = chat_memory.build_context(
        summary=chat.get("compacted_summary"),
        facts=profile_store.get_facts(user_id=user.id),
        messages=history,
        summarized_count=summarized,
    )

    if request.preview:
        payload = _execute_command(
            command, request.modality, user, context,
            chat_id=chat_id, preview=True,
        )
        if payload.get("needs_confirmation"):
            # Nothing is saved yet: the chat only records what actually ran.
            return payload
    else:
        payload = _execute_command(command, request.modality, user, context)

    return _save_chat_turn(
        chat, history, summarized, command, request.modality, payload,
        background_tasks, user,
    )


def _run_refs(payload: dict) -> list[dict]:
    """The history rows behind a reply, so the chat can show steps, undo and resume."""

    refs = []
    for run in payload.get("skill_runs") or []:
        record = run.execution_history or {}
        if record.get("id"):
            refs.append({"id": record["id"], "environment": run.environment})
    return refs


def _save_chat_turn(
    chat: dict,
    history: list[dict],
    summarized: int,
    command: str,
    modality: str,
    payload: dict,
    background_tasks: BackgroundTasks,
    user: User,
) -> dict:
    """Save one finished turn (user message + reply) and maybe schedule compaction."""

    chat_id = chat["id"]
    success, skills = _run_summary(payload)
    resolved_ids = [
        item.skill_id for item in (payload.get("resolved_skills") or [])
    ]

    user_message = chat_store.add_message(
        chat_id,
        role="user",
        content=command,
        modality=modality,
        user_id=user.id,
    )
    assistant_message = chat_store.add_message(
        chat_id,
        role="assistant",
        content=payload["text"],
        modality=modality,
        speakable=payload.get("speakable"),
        resolved_skill_ids=resolved_ids,
        meta={"success": success, "skills": skills, "runs": _run_refs(payload)},
        user_id=user.id,
    )

    is_first = not history and chat.get("title") == chat_store.DEFAULT_TITLE
    updated_chat = chat_store.update_chat(
        chat_id,
        {"title": chat_memory.make_title(command)} if is_first else {},
        user_id=user.id,
    ) or chat

    all_messages = [*history, user_message, assistant_message]
    if chat_memory.messages_to_compact(all_messages, summarized):
        background_tasks.add_task(
            chat_memory.compact_chat,
            chat,
            all_messages,
            user_id=user.id,
        )

    return {
        **payload,
        "chat": updated_chat,
        "user_message": user_message,
        "assistant_message": assistant_message,
    }


@app.post("/chats/{chat_id}/confirm")
def confirm_chat_run(
    chat_id: str,
    request: ConfirmRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(current_user),
):
    """Run a previewed plan exactly as shown, then save the turn to the chat."""

    chat = _chat_or_404(chat_id, user)
    pending = pending_runs.take(request.token, user_id=user.id, chat_id=chat_id)
    if pending is None:
        raise HTTPException(
            status_code=404,
            detail="That preview expired or was already used. Please ask again.",
        )

    history = chat_store.list_messages(chat_id, user_id=user.id)
    summarized = int(chat.get("summarized_count") or 0)
    payload = _execute_command(
        pending.command, pending.modality, user, pending=pending
    )
    return _save_chat_turn(
        chat, history, summarized, pending.command, pending.modality, payload,
        background_tasks, user,
    )


@app.delete("/chats/{chat_id}/pending/{token}")
def cancel_chat_run(
    chat_id: str,
    token: str,
    user: User = Depends(current_user),
):
    """Drop a previewed plan the user decided not to run."""

    _chat_or_404(chat_id, user)
    pending_runs.discard(token, user_id=user.id, chat_id=chat_id)
    return {"cancelled": True}


@app.get("/memory")
def get_memory(user: User = Depends(current_user)):
    """What CopyCat remembers about the signed-in user."""

    return {"facts": profile_store.get_facts(user_id=user.id)}


@app.delete("/memory/{fact_id}")
def forget_fact(fact_id: str, user: User = Depends(current_user)):
    facts = profile_store.get_facts(user_id=user.id)
    kept = [fact for fact in facts if fact.get("id") != fact_id]
    if len(kept) == len(facts):
        raise HTTPException(status_code=404, detail="Fact not found.")
    profile_store.save_facts(kept, user_id=user.id)
    return {"facts": kept}


@app.delete("/memory")
def forget_everything(user: User = Depends(current_user)):
    profile_store.clear_facts(user_id=user.id)
    return {"facts": []}


class ProviderRequest(BaseModel):
    kind: str
    model: str = ""
    api_key: str = ""
    base_url: str = ""
    verify: bool = True


def _providers_payload() -> dict:
    from backend.ai.llm import capability_warnings

    providers = get_providers()
    return {
        "providers": [
            {**public_view(p, primary=(index == 0)), "warnings": capability_warnings(p)}
            for index, p in enumerate(providers)
        ],
        "presets": preset_view(),
    }


@app.get("/settings/providers")
def list_ai_providers():
    return _providers_payload()


@app.post("/settings/providers")
def add_ai_provider(request: ProviderRequest):
    """Add a bring-your-own-key provider; by default a tiny test call must succeed first."""

    try:
        provider = build_provider(
            request.kind, request.model, request.api_key, request.base_url
        )
    except ProviderError as error:
        raise HTTPException(status_code=400, detail=str(error))

    if request.verify:
        from backend.ai.llm import verify_provider

        try:
            verify_provider(provider)
        except Exception as error:
            log.warning("provider verify failed (%s): %s", provider.kind, error)
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Could not use {provider.label} ({provider.model}): "
                    f"{str(error).splitlines()[0][:300] if str(error) else 'unknown error'}"
                ),
            )

    add_provider(provider)
    log.info("AI provider added: %s (%s)", provider.kind, provider.model)
    return _providers_payload()


@app.post("/settings/providers/{provider_id}/primary")
def make_ai_provider_primary(provider_id: str):
    if not make_primary(provider_id):
        raise HTTPException(
            status_code=404,
            detail="Provider not found (only providers you added can be reordered).",
        )
    return _providers_payload()


@app.delete("/settings/providers/{provider_id}")
def delete_ai_provider(provider_id: str):
    if not remove_provider(provider_id):
        raise HTTPException(
            status_code=404,
            detail="Provider not found (providers from .env can't be removed here).",
        )
    return _providers_payload()


class WorkspaceRequest(BaseModel):
    path: str


@app.get("/settings/workspace")
def read_workspace_setting():
    workspace = get_workspace()
    return {"path": str(workspace), "exists": workspace.is_dir()}


@app.put("/settings/workspace")
def update_workspace_setting(request: WorkspaceRequest):
    try:
        workspace = set_workspace(request.path)
    except WorkspaceError as error:
        raise HTTPException(status_code=400, detail=str(error))

    log.info("workspace set to %s", workspace)
    return {"path": str(workspace), "exists": True}


@app.get("/test-gemini")
def test_gemini_connection():

    response = test_gemini()

    return {
        "response": response
    }


@app.post("/voice/start")
def start_voice_session(user: User = Depends(current_user)):
    global _voice_session, _voice_task

    if _voice_task and not _voice_task.done():
        raise HTTPException(
            status_code=409,
            detail="A voice session is already running.",
        )

    _voice_session = VoiceSession(user_id=user.id)
    _voice_task = asyncio.create_task(_voice_session.run())

    return {"message": "Voice session started. Talk to CopyCat."}


@app.post("/voice/stop")
def stop_voice_session():
    global _voice_session, _voice_task

    if not _voice_task or _voice_task.done():
        raise HTTPException(
            status_code=409,
            detail="No voice session is running.",
        )

    _voice_task.cancel()

    if _voice_session and _voice_session.audio_stream:
        _voice_session.audio_stream.close()

    _voice_task = None
    _voice_session = None

    return {"message": "Voice session stopped."}
