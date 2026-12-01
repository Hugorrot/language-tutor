"""FastAPI app: every endpoint in API.md. Owner: frontend, review & integration.

Run from the backend/ folder:  uvicorn api:app --reload
"""
import json
import time
import threading
import logging
import os

from openai import APIConnectionError, APIStatusError, APITimeoutError

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse

import config
from auth import AuthMiddleware, current_user_id, is_admin, premium_access
from request_provider import ProviderMiddleware, current_provider
from settings_import import MAX_BYTES, install_environment
from analysis import placement
from analysis.error_extractor import extract_errors
from analysis.summary import session_summary
from cards import scheduler
from cards.generator import generate_cards
from data import db
from memory import concepts, retrieval
from schemas import AdminDecision, CardUpdate, LearnerCreate, LearnerError, LearnerUpdate, ReviewAnswer, SessionEnd, SessionStart
from uuid import UUID
from tutor import conversation, planner
from tutor.llm import Timer
from voice import asr, tts

app = FastAPI(title="Yapper")
api = APIRouter(prefix="/api")
_finish_lock = threading.Lock()
log = logging.getLogger(__name__)


@api.post("/settings/environment")
async def import_environment(request: Request, file: UploadFile = File(...)):
    """Local setup only. File contents and credentials are never sent back to the browser."""
    origin = request.headers.get("origin", "")
    local_origins = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (8000, 5173)}
    if os.getenv("VERCEL") or not request.client or request.client.host not in ("127.0.0.1", "::1") or (origin and origin not in local_origins):
        raise HTTPException(403, "Environment import is only available on this computer.")
    if file.filename != ".env":
        raise HTTPException(400, "Choose a file named .env.")
    content = await file.read(MAX_BYTES + 1)
    try:
        provider = install_environment(config.BASE_DIR / ".env", content)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"provider": provider, "restart_required": True}


def _voice_error_detail(exc: Exception) -> str:
    if isinstance(exc, RuntimeError):
        return str(exc)
    if isinstance(exc, APIStatusError):
        if exc.status_code == 401:
            return "Speech provider rejected the API key. Check the selected provider's key."
        if exc.status_code == 402:
            return "Speech provider needs credits. You can use browser voice or type your message."
        if exc.status_code == 429:
            return "Speech provider rate limit reached. Wait a moment or type your message."
        return f"Speech provider rejected the request (HTTP {exc.status_code}). Check the speech model."
    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        return "Speech provider could not be reached. Check your connection or type your message."
    return "Speech provider failed. You can continue by typing."

# Lets the frontend run on another local dev server (e.g. VS Code Live Server) during development.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(ProviderMiddleware)
app.add_middleware(AuthMiddleware)


@app.on_event("startup")
def startup() -> None:
    db.init_db()
    if config.AUTH_ENABLED:
        db.query("SELECT owner_id FROM learners LIMIT 0")
    if config.APPROVAL_REQUIRED:
        db.query("SELECT user_id FROM premium_memberships LIMIT 0")
    if config.ADMIN_ENABLED:
        db.query("SELECT user_id FROM platform_admins LIMIT 0")
    retrieval.backfill_languages()


def _language_or_400(language: str) -> str:
    if language not in config.SUPPORTED_LANGUAGES:
        raise HTTPException(400, f"Unsupported language: {language}")
    return language


def _learner_or_404(learner_id: int) -> dict:
    learner = db.get_learner(learner_id)
    if not learner or (config.AUTH_ENABLED and str(learner["owner_id"]) != current_user_id.get()):
        raise HTTPException(404, "Learner not found")
    return learner


def _session_or_404(session_id: int) -> dict:
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    _learner_or_404(session["learner_id"])
    return session


def _card_or_404(card_id: int) -> dict:
    card = db.query_one("SELECT * FROM cards WHERE id = ?", (card_id,))
    if not card:
        raise HTTPException(404, "Card not found")
    _learner_or_404(card["learner_id"])
    return card


# ---------------- Learner ----------------

@api.get("/auth/config")
def auth_config():
    return {"enabled": config.AUTH_ENABLED,
            "approval_required": config.APPROVAL_REQUIRED,
            "url": config.SUPABASE_URL if config.AUTH_ENABLED else "",
            "key": config.SUPABASE_PUBLISHABLE_KEY if config.AUTH_ENABLED else ""}


@api.get("/auth/access")
def auth_access():
    return {"approved": premium_access(current_user_id.get()), "admin": is_admin(current_user_id.get())}


def _admin_or_403() -> None:
    if not is_admin(current_user_id.get()):
        raise HTTPException(403, "Admin access is required.")


@api.get("/admin/accounts")
def admin_accounts(offset: int = 0):
    _admin_or_403()
    if offset < 0:
        raise HTTPException(400, "Invalid page offset")
    total = db.query_one("SELECT COUNT(*) AS n FROM auth.users")["n"]
    rows = db.query(
        """SELECT u.id, u.email, u.created_at, m.status,
                  (m.expires_at IS NOT NULL AND m.expires_at <= CURRENT_TIMESTAMP) AS expired,
                  a.user_id IS NOT NULL AS admin
           FROM auth.users u LEFT JOIN premium_memberships m ON m.user_id = u.id
           LEFT JOIN platform_admins a ON a.user_id = u.id
           ORDER BY u.created_at DESC LIMIT 50 OFFSET ?""", (offset,))
    return {"accounts": [{"user_id": str(r["id"]), "email": r["email"],
                          "created_at": r["created_at"], "status": r["status"] or "pending",
                          "expired": bool(r["expired"]), "admin": bool(r["admin"])} for r in rows],
            "total": total, "offset": offset}


@api.post("/admin/accounts/{user_id}/decision")
def admin_decision(user_id: UUID, body: AdminDecision):
    _admin_or_403()
    target = str(user_id)
    if is_admin(target):
        raise HTTPException(400, "Admin accounts are managed in Supabase SQL Editor.")
    if not db.query_one("SELECT id FROM auth.users WHERE id = ?", (target,)):
        raise HTTPException(404, "Account not found")
    status = "active" if body.action == "approve" else "revoked"
    db.query_one(
        """INSERT INTO premium_memberships (user_id, status) VALUES (?, ?)
           ON CONFLICT (user_id) DO UPDATE SET status = EXCLUDED.status,
               expires_at = NULL, approved_at = CURRENT_TIMESTAMP
           RETURNING user_id""", (target, status))
    return {"user_id": target, "status": status}

@api.post("/learner")
def create_learner(body: LearnerCreate):
    if config.AUTH_ENABLED:
        learner_id = db.execute(
            "INSERT INTO learners (owner_id, name, target_language, explanation_language, goal) VALUES (?, ?, ?, ?, ?)",
            (current_user_id.get(), body.name, body.target_language, body.explanation_language, body.goal))
    else:
        learner_id = db.execute(
            "INSERT INTO learners (name, target_language, explanation_language, goal) VALUES (?, ?, ?, ?)",
            (body.name, body.target_language, body.explanation_language, body.goal))
    return {"learner_id": learner_id}


@api.get("/learners")
def list_learners():
    """Profiles belonging to the signed-in user, or all profiles in local-only mode."""
    rows = (db.query("SELECT id, name FROM learners WHERE owner_id = ? ORDER BY id", (current_user_id.get(),))
            if config.AUTH_ENABLED else db.query("SELECT id, name FROM learners ORDER BY id"))
    return {"learners": [{"learner_id": r["id"], "name": r["name"], "languages": db.languages_of(r["id"])}
                         for r in rows]}


@api.get("/learner/{learner_id}")
def get_learner(learner_id: int):
    l = _learner_or_404(learner_id)
    return {"learner_id": l["id"], "name": l["name"], "target_language": l["target_language"],
            "explanation_language": l["explanation_language"], "goal": l["goal"],
            "level": db.get_level(l["id"], l["target_language"]),
            "voice_enabled": (current_provider.get().name == "openai" if current_provider.get() else config.FAKE_LLM or not config.TEXT_ONLY or config.OPENROUTER_VOICE),
            "tts_enabled": (current_provider.get().name == "openai" if current_provider.get() else not config.FAKE_LLM and config.TTS_PROVIDER != "browser"),
            "languages": db.languages_of(l["id"]),
            "supported_languages": list(config.SUPPORTED_LANGUAGES)}


@api.patch("/learner/{learner_id}")
def update_learner(learner_id: int, body: LearnerUpdate):
    """Change profile settings, e.g. the explanation language. Affects new summaries, rules and cards;
    what was already generated stays in the old language."""
    _learner_or_404(learner_id)
    changes = body.model_dump(exclude_none=True)
    level, language = changes.pop("level", None), changes.pop("language", None)
    if "name" in changes:
        changes["name"] = changes["name"].strip()
        if not changes["name"]:
            raise HTTPException(400, "The name cannot be empty")
    if "explanation_language" in changes:
        _language_or_400(changes["explanation_language"])
    for field, value in changes.items():          # field names come from the schema, not the user
        db.execute(f"UPDATE learners SET {field} = ? WHERE id = ?", (value, learner_id))
    if level:
        language = _language_or_400(language) if language else db.get_learner(learner_id)["target_language"]
        db.set_level(learner_id, language, level)
        return {**get_learner(learner_id), "target_language": language, "level": level}
    return get_learner(learner_id)


# ---------------- Conversation ----------------

@api.post("/session/start")
def start_session(body: SessionStart):
    _learner_or_404(body.learner_id)
    language = _language_or_400(body.target_language) if body.target_language else None
    learner = db.learner_in(body.learner_id, language)
    language = learner["target_language"]
    # Remember the choice: next time the app opens on this language.
    db.execute("UPDATE learners SET target_language = ? WHERE id = ?", (language, learner["id"]))
    session_id = db.execute("INSERT INTO sessions (learner_id, scenario, language) VALUES (?, ?, ?)",
                            (learner["id"], body.scenario, language))
    is_placement = body.scenario == placement.SCENARIO
    plan = [] if is_placement else planner.plan(learner["id"], language)
    planner.save_plan(session_id, plan)
    # Memory is retrieved once here and stored, so later turns don't repeat the search.
    db.execute("UPDATE sessions SET memory = ? WHERE id = ?",
               ("" if is_placement else planner.memory_block(learner["id"], language, body.scenario), session_id))
    session = db.get_session(session_id)
    targets = [t["text"] for t in plan]

    tutor_text = conversation.opening_line(learner, session)
    db.add_message(session_id, "tutor", tutor_text)
    try:
        audio_b64 = tts.text_to_speech_b64(tutor_text, learner["target_language"])
        audio_error = False
    except Exception as exc:
        audio_b64 = ""  # a speech provider outage must not strand a started conversation
        audio_error = _voice_error_detail(exc)
    return {"session_id": session_id, "tutor_text": tutor_text, "audio_b64": audio_b64, "targets": targets,
            "target_language": language, "level": learner["level"], "audio_error": audio_error}


@api.get("/session/active")
def active_session(learner_id: int):
    _learner_or_404(learner_id)
    session = db.query_one("""SELECT * FROM sessions WHERE learner_id = ? AND ended_at IS NULL
                              AND discarded = 0 ORDER BY id DESC LIMIT 1""", (learner_id,))
    if not session:
        return {"session": None}
    return {"session": {"session_id": session["id"], "scenario": session["scenario"],
                        "language": session["language"], "messages": db.get_messages(session["id"]),
                        "targets": json.loads(session.get("targets") or "[]")}}


@api.delete("/session/{session_id}")
def discard_session(session_id: int, learner_id: int):
    session = _session_or_404(session_id)
    if session["learner_id"] != learner_id:
        raise HTTPException(404, "Session not found")
    if session["ended_at"]:
        raise HTTPException(409, "This conversation is already finished")
    if db.query_one("SELECT id FROM errors WHERE session_id = ? LIMIT 1", (session_id,)):
        raise HTTPException(409, "This conversation has analysis in progress. Retry finishing it instead.")
    db.execute("UPDATE sessions SET discarded = 1, ended_at = datetime('now') WHERE id = ?", (session_id,))
    return {"ok": True}


@api.post("/session/turn")
async def session_turn(session_id: int = Form(...), text: str | None = Form(None),
                       audio: UploadFile | None = File(None)):
    session = _session_or_404(session_id)
    learner = db.learner_for_session(session)
    started = time.perf_counter()
    user_text, tutor_text, timings = await _prepare_turn(session_id, text, audio, session, learner)
    audio_error = None
    try:
        with Timer() as t:
            audio_b64 = tts.text_to_speech_b64(tutor_text, learner["target_language"])
        timings["tts"] = t.ms
    except Exception as exc:
        audio_b64 = ""
        audio_error = _voice_error_detail(exc)
        log.warning("Speech synthesis failed: %s", audio_error)
    timings["total"] = round((time.perf_counter() - started) * 1000)

    db.add_message(session_id, "tutor", tutor_text, timings=timings)
    return {"user_text": user_text, "tutor_text": tutor_text, "audio_b64": audio_b64,
            "audio_error": audio_error, "timings_ms": timings}


async def _prepare_turn(session_id: int, text: str | None, audio: UploadFile | None,
                        session: dict, learner: dict) -> tuple[str, str, dict]:
    timings = {"asr": 0, "memory": 0, "llm": 0, "tts": 0}
    if audio is not None:
        if current_provider.get() and current_provider.get().name == "openrouter" or (not current_provider.get() and config.TEXT_ONLY and not config.FAKE_LLM and not config.OPENROUTER_VOICE):
            raise HTTPException(400, "Microphone input needs a speech-to-text provider. Type your message in text-only mode.")
        audio_bytes = await audio.read()
        try:
            with Timer() as t:
                user_text = asr.speech_to_text(audio_bytes, audio.filename or "speech.webm", learner["target_language"])
        except APIStatusError as exc:
            log.warning("Speech transcription provider rejected request: status=%s", exc.status_code)
            raise HTTPException(502, _voice_error_detail(exc)) from exc
        except (APIConnectionError, APITimeoutError) as exc:
            log.warning("Speech transcription provider connection failed: %s", type(exc).__name__)
            raise HTTPException(503, _voice_error_detail(exc)) from exc
        except Exception as exc:
            log.exception("Unexpected speech transcription failure")
            raise HTTPException(502, "Speech transcription failed. Please type your message and check the server log.") from exc
        timings["asr"] = t.ms
    elif text:
        user_text = text.strip()
    else:
        raise HTTPException(400, "Send either 'audio' or 'text'")
    if not user_text:
        raise HTTPException(422, "I couldn't hear anything. Hold the button while you speak, a bit closer to the mic.")
    db.add_message(session_id, "user", user_text)
    with Timer() as t:
        extra_memory = ("" if session["scenario"] == placement.SCENARIO else
                        planner.turn_memory(learner["id"], learner["target_language"], user_text))
    timings["memory"] = t.ms
    with Timer() as t:
        tutor_text = conversation.tutor_reply(learner, session, extra_memory)
    timings["llm"] = t.ms
    return user_text, tutor_text, timings


@api.post("/session/turn/stream")
async def session_turn_stream(session_id: int = Form(...), text: str | None = Form(None),
                              audio: UploadFile | None = File(None)):
    """NDJSON: reply, one audio event per sentence, then timings. The old JSON endpoint remains."""
    session = _session_or_404(session_id)
    learner = db.learner_for_session(session)
    started = time.perf_counter()
    user_text, tutor_text, timings = await _prepare_turn(session_id, text, audio, session, learner)

    def events():
        try:
            yield json.dumps({"type": "reply", "user_text": user_text, "tutor_text": tutor_text}, ensure_ascii=False) + "\n"
            try:
                with Timer() as speech:
                    for sentence in tts.sentences(tutor_text):
                        audio_b64 = tts.text_to_speech_b64(sentence, learner["target_language"])
                        yield json.dumps({"type": "audio", "audio_b64": audio_b64}) + "\n"
                timings["tts"] = speech.ms
            except Exception as exc:
                # Preserve the transcript and let the learner continue in text mode.
                log.warning("Speech synthesis failed: %s", _voice_error_detail(exc))
                yield json.dumps({"type": "audio_error", "message": _voice_error_detail(exc)}) + "\n"
        finally:
            timings["total"] = round((time.perf_counter() - started) * 1000)
            db.add_message(session_id, "tutor", tutor_text, timings=timings)
        yield json.dumps({"type": "done", "timings_ms": timings}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


@api.post("/session/end")
def end_session(body: SessionEnd):
    # A retry must return the same result; concurrent clicks must not create duplicate cards.
    with _finish_lock:
        return _finish_session(body)


def _finish_session(body: SessionEnd):
    session = _session_or_404(body.session_id)
    if session["discarded"]:
        raise HTTPException(409, "This conversation was discarded")
    if session["result_json"]:
        return json.loads(session["result_json"])
    if session["ended_at"]:
        raise HTTPException(409, "This conversation was already finished")
    learner = db.learner_for_session(session)
    lang, expl, level = learner["target_language"], learner["explanation_language"], learner["level"]

    transcript = conversation.transcript_text(session["id"])
    if session["scenario"] == placement.SCENARIO:
        learner_turns = [m["text"] for m in db.get_messages(session["id"]) if m["role"] == "user"]
        result = placement.finish_placement(learner["id"], lang, transcript, learner_turns)
        output = {"summary": "", "errors": [], "cards": [], "level_suggestion": None,
                  "placement_result": result}
        db.execute("UPDATE sessions SET ended_at = datetime('now'), summary = ?, result_json = ? WHERE id = ?",
                   (f"Placement estimate: {result['level']}" if result else "Placement incomplete",
                    json.dumps(output), session["id"]))
        return output
    if "LEARNER:" not in transcript:
        output = {"summary": "", "errors": [], "cards": [], "level_suggestion": None}
        db.execute("UPDATE sessions SET ended_at = datetime('now'), result_json = ? WHERE id = ?",
                   (json.dumps(output), session["id"]))
        return output

    # 1. Errors -> database
    saved_errors = db.query("SELECT * FROM errors WHERE session_id = ? ORDER BY id", (session["id"],))
    if saved_errors:
        errors = [LearnerError(**r) for r in saved_errors]
        error_ids = [r["id"] for r in saved_errors]
    else:
        errors = extract_errors(transcript, lang, expl, level)
        error_ids = [db.execute(
            """INSERT INTO errors (session_id, learner_id, language, type, original, correction, rule, target_word)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (session["id"], learner["id"], lang, e.type, e.original, e.correction, e.rule, e.target_word))
            for e in errors]

    # 2. Same mistake as before? Group it with past errors (vector DB), so it is counted once.
    if saved_errors and all(r["concept_id"] is not None for r in saved_errors):
        concept_ids = [r["concept_id"] for r in saved_errors]
    else:
        concept_ids = concepts.assign_concepts(learner["id"], lang, session["id"], errors, error_ids)

    # 3. Cards. With the vector DB, a mistake that already has cards gets those cards back
    #    for review instead of near-duplicate new ones.
    to_card = list(zip(errors, error_ids))
    if config.MEMORY_MODE == "vector":
        known = concepts.concepts_with_cards(learner["id"], lang, session["id"])
        concepts.refresh_cards(learner["id"], known & set(concept_ids), scheduler.now_iso())
        to_card = [(e, i) for e, i, c in zip(errors, error_ids, concept_ids) if c not in known]
    existing_ids = {r["error_id"] for r in db.query(
        "SELECT error_id FROM cards WHERE learner_id = ? AND error_id IN (SELECT id FROM errors WHERE session_id = ?)",
        (learner["id"], session["id"]))}
    to_card = [(e, i) for e, i in to_card if i not in existing_ids]
    drafts = generate_cards([e for e, _ in to_card], [i for _, i in to_card], lang, expl, level)
    for c in drafts:
        state, due = scheduler.new_card_state()
        db.execute(
            """INSERT INTO cards (learner_id, error_id, language, kind, front, back, explanation, fsrs_state, due)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (learner["id"], c.error_id, lang, c.kind, c.front, c.back, c.explanation, state, due),
        )
    cards_out = [{"card_id": c["id"], "kind": c["kind"], "front": c["front"],
                  "back": c["back"], "explanation": c["explanation"]} for c in db.query(
        """SELECT c.* FROM cards c JOIN errors e ON e.id = c.error_id
           WHERE e.session_id = ? AND c.deleted = 0 ORDER BY c.id""", (session["id"],))]

    # 4. Summary
    summary = session["summary"] if session["summary"] is not None else session_summary(transcript, lang, expl)
    db.execute("UPDATE sessions SET summary = ? WHERE id = ?", (summary, session["id"]))

    # 5. Fixed mistakes: a targeted concept that did not come back counts as one clean session, but
    #    only if the session was long enough and, for single-word targets, the learner used the word.
    #    It is marked fixed after config.FIXED_AFTER_CLEAN_SESSIONS clean sessions (memory/concepts.py).
    learner_turns = [m["text"].lower() for m in db.get_messages(session["id"]) if m["role"] == "user"]
    if config.MEMORY_MODE == "vector" and len(learner_turns) >= config.MIN_TURNS_FOR_FIXED:
        targeted = set(json.loads(session.get("target_concepts") or "[]"))
        practised = set()
        for cid in targeted:
            word = db.query_one("SELECT target_word FROM errors WHERE id = ?", (cid,))
            word = (word or {}).get("target_word")
            if not word or len(word.split()) > 2 or any(word.lower() in t for t in learner_turns):
                practised.add(cid)
        concepts.update_fixed(learner["id"], targeted, set(concept_ids), practised)

    # 6. Long-term memory: what the learner said and the summary go into the vector DB.
    try:
        retrieval.index_session(learner["id"], lang, session["id"], summary)
    except Exception as exc:
        print(f"optional memory indexing skipped: {exc!r}")

    # 7. Ready for the next level? Only a suggestion: the learner decides (PATCH /api/learner).
    try:
        level_suggestion = placement.suggest_level_up(learner["id"], lang, level, session["id"])
    except Exception as exc:   # never lose the session's results because of this optional step
        print(f"level suggestion skipped: {exc!r}")
        level_suggestion = None

    output = {"summary": summary,
            "errors": [e.model_dump() for e in errors[: config.MAX_ERRORS_IN_SUMMARY]],
            "cards": cards_out,
            "level_suggestion": level_suggestion}
    db.execute("UPDATE sessions SET ended_at = datetime('now'), result_json = ? WHERE id = ?",
               (json.dumps(output), session["id"]))
    return output


@api.delete("/cards/{card_id}")
def delete_card(card_id: int):
    _card_or_404(card_id)
    db.execute("UPDATE cards SET deleted = 1 WHERE id = ?", (card_id,))
    return {"ok": True}


@api.patch("/cards/{card_id}")
def update_card(card_id: int, body: CardUpdate):
    _card_or_404(card_id)
    card = db.query_one("SELECT kind FROM cards WHERE id = ? AND deleted = 0", (card_id,))
    if not card:
        raise HTTPException(404, "Card not found")
    front, back = body.front.strip(), body.back.strip()
    if not front or not back or front == back or (card["kind"] == "cloze" and front.count("___") != 1):
        raise HTTPException(400, "Enter a question and answer; gap cards need exactly one ___.")
    db.execute("UPDATE cards SET front = ?, back = ?, explanation = ? WHERE id = ?",
               (front, back, body.explanation.strip(), card_id))
    return {"card_id": card_id, "kind": card["kind"], "front": front, "back": back,
            "explanation": body.explanation.strip()}


# ---------------- Review ----------------

def _card_audio_text(card: dict) -> str:
    """The target-language sentence to read aloud for a card."""
    if card["kind"] == "cloze":
        return card["front"].replace("___", card["back"])
    if card["kind"] == "reverse":
        return card["back"]
    return card["front"]


def _you_said(session_id: int | None, mistake: str | None) -> str | None:
    """The learner's full sentence that contained the mistake, so a card has its context."""
    if not session_id or not mistake:
        return mistake
    contains = "POSITION(LOWER(?) IN LOWER(text)) > 0" if config.DATABASE_URL else "INSTR(LOWER(text), LOWER(?)) > 0"
    row = db.query_one(
        f"SELECT text FROM messages WHERE session_id = ? AND role = 'user' AND {contains} ORDER BY id LIMIT 1",
        (session_id, mistake))
    return row["text"] if row else mistake


@api.get("/review/due")
def review_due(learner_id: int, language: str | None = None):
    """Due cards. Without `language`: all languages; due_by_language tells how many per language."""
    _learner_or_404(learner_id)
    now = scheduler.now_iso()
    lang_filter = "AND language = ?" if language else ""
    params = (learner_id, now, language) if language else (learner_id, now)
    rows = db.query(
        f"""SELECT c.id, c.kind, c.front, c.back, c.explanation, c.language,
                   e.original AS mistake, e.session_id AS error_session
            FROM cards c LEFT JOIN errors e ON e.id = c.error_id
            WHERE c.learner_id = ? AND c.deleted = 0 AND c.due <= ? {lang_filter.replace("language", "c.language")}
            ORDER BY c.due LIMIT 20""", params)
    by_lang = db.query("""SELECT language, COUNT(*) AS n FROM cards WHERE learner_id = ? AND deleted = 0 AND due <= ?
                          GROUP BY language""", (learner_id, now))
    cards = [{"card_id": r["id"], "kind": r["kind"], "front": r["front"], "back": r["back"],
              "explanation": r["explanation"], "language": r["language"],
              "mistake": r["mistake"], "you_said": _you_said(r["error_session"], r["mistake"])} for r in rows]
    due_by_language = {r["language"]: r["n"] for r in by_lang}
    cards_total = db.query_one(
        "SELECT COUNT(*) AS n FROM cards WHERE learner_id = ? AND deleted = 0", (learner_id,))["n"]
    return {"cards": cards, "due_count": due_by_language.get(language, 0) if language else sum(due_by_language.values()),
            "due_by_language": due_by_language, "cards_total": cards_total}


@api.get("/cards/{card_id}/audio")
def card_audio(card_id: int):
    _card_or_404(card_id)
    card = db.query_one(
        """SELECT c.*, COALESCE(c.language, l.target_language) AS target_language
           FROM cards c JOIN learners l ON l.id = c.learner_id WHERE c.id = ?""",
        (card_id,),
    )
    if not card:
        raise HTTPException(404, "Card not found")
    try:
        return {"audio_b64": tts.cached_tts_b64(_card_audio_text(card), card["target_language"])}
    except Exception as exc:
        raise HTTPException(502, _voice_error_detail(exc)) from exc


@api.post("/review/answer")
def review_answer(body: ReviewAnswer):
    _card_or_404(body.card_id)
    card = db.query_one("SELECT fsrs_state FROM cards WHERE id = ?", (body.card_id,))
    if not card:
        raise HTTPException(404, "Card not found")
    state, due = scheduler.review(card["fsrs_state"], body.rating)
    db.execute("UPDATE cards SET fsrs_state = ?, due = ? WHERE id = ?", (state, due, body.card_id))
    db.execute("INSERT INTO reviews (card_id, rating) VALUES (?, ?)", (body.card_id, body.rating))
    return {"next_due": due}


# ---------------- Progress ----------------

@api.get("/progress")
def progress(learner_id: int, language: str | None = None):
    """Stats for one language (default: the language of the learner's last session)."""
    _learner_or_404(learner_id)
    learner = db.learner_in(learner_id, language)
    lang = learner["target_language"]
    sessions = db.query_one(
        "SELECT COUNT(*) AS n FROM sessions WHERE learner_id = ? AND language = ? AND ended_at IS NOT NULL AND discarded = 0",
        (learner_id, lang))["n"]
    sessions_in_progress = db.query_one(
        "SELECT COUNT(*) AS n FROM sessions WHERE learner_id = ? AND language = ? AND ended_at IS NULL",
        (learner_id, lang))["n"]
    words = db.query_one(
        """SELECT COALESCE(SUM(LENGTH(m.text) - LENGTH(REPLACE(m.text, ' ', '')) + 1), 0) AS w
           FROM messages m JOIN sessions s ON s.id = m.session_id
           WHERE s.learner_id = ? AND s.language = ? AND s.ended_at IS NOT NULL AND s.discarded = 0 AND m.role = 'user'""",
        (learner_id, lang))["w"]
    cards_total = db.query_one(
        "SELECT COUNT(*) AS n FROM cards WHERE learner_id = ? AND language = ? AND deleted = 0",
        (learner_id, lang))["n"]
    cards_due = db.query_one(
        "SELECT COUNT(*) AS n FROM cards WHERE learner_id = ? AND language = ? AND deleted = 0 AND due <= ?",
        (learner_id, lang, scheduler.now_iso()))["n"]
    acc = db.query_one(
        """SELECT AVG(CASE WHEN r.rating >= 3 THEN 1.0 ELSE 0.0 END) AS a FROM reviews r
           JOIN cards c ON c.id = r.card_id WHERE c.learner_id = ? AND c.language = ?""", (learner_id, lang))["a"]
    by = "concept" if config.MEMORY_MODE == "vector" else "rule"
    top_errors = concepts.top_mistakes(learner_id, lang, limit=5, by=by)
    return {
        "language": lang,
        "languages": db.languages_of(learner_id),
        "sessions": sessions,
        "sessions_in_progress": sessions_in_progress,
        "minutes_spoken": round(words / 100, 1),  # rough estimate for typed or spoken words
        "level": learner["level"],
        "cards_total": cards_total,
        "cards_due": cards_due,
        "review_accuracy": round(acc, 2) if acc is not None else None,
        "top_errors": [{"rule": e["rule"], "count": e["count"], "sessions": e["sessions"],
                        "fixed": bool(e["fixed"]), "concept_id": e["concept_id"]} for e in top_errors],
    }


@api.get("/mistakes/{concept_id}")
def mistake_occurrences(concept_id: int, learner_id: int):
    """Every time the learner made one recurring mistake (one concept), with the sentence they said.
    The concept groups reworded versions of the same mistake (vector DB), so this is
    "how many times, and where, did I get this wrong?"."""
    _learner_or_404(learner_id)
    rows = db.query(
        """SELECT e.original, e.correction, e.rule, e.session_id, s.started_at
           FROM errors e JOIN sessions s ON s.id = e.session_id
           WHERE e.learner_id = ? AND e.concept_id = ? ORDER BY e.id DESC""",
        (learner_id, concept_id))
    if not rows:
        raise HTTPException(404, "Mistake not found")
    return {"concept_id": concept_id, "count": len(rows), "occurrences": [
        {"original": r["original"], "correction": r["correction"], "rule": r["rule"],
         "you_said": _you_said(r["session_id"], r["original"]), "date": r["started_at"]} for r in rows]}


# ---------------- Memory ----------------

@api.get("/memory/search")
def memory_search(learner_id: int, q: str, language: str | None = None):
    """How often the learner said something: exact count + similar sentences from the vector DB."""
    _learner_or_404(learner_id)
    if not q.strip():
        raise HTTPException(400, "Empty query")
    return retrieval.count_said(learner_id, q, language)


app.include_router(api)

# Vercel serves the built frontend through its CDN. Locally, FastAPI serves it too.
if not os.getenv("VERCEL"):
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
