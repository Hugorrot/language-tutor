"""Import a local configuration file without exposing credentials to the UI."""
from io import StringIO
import os
from pathlib import Path
import tempfile

from dotenv import dotenv_values

ALLOWED = {
    "AI_PROVIDER", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "TEXT_ONLY", "OPENROUTER_VOICE",
    "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "ELEVENLABS_TTS_MODEL", "TTS_PROVIDER",
    "OPENROUTER_ASR_MODEL", "OPENROUTER_TTS_MODEL", "FAKE_LLM", "LLM_MODEL",
    "OPENROUTER_LLM_MODEL", "OPENAI_LLM_MODEL", "EVAL_COMPARISON_MODEL", "ASR_MODEL",
    "TTS_MODEL", "TTS_VOICE", "EMBEDDING_MODEL", "MEMORY_MODE",
    "CONCEPT_SIMILARITY_LOW", "CONCEPT_SIMILARITY_HIGH",
}
MAX_BYTES = 16 * 1024


def validate_environment(content: bytes) -> str:
    """Return the selected provider, or reject an unsafe/incomplete file."""
    if not content or len(content) > MAX_BYTES:
        raise ValueError("Choose a nonempty .env file smaller than 16 KB.")
    try:
        source = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("The .env file must be UTF-8 text.") from exc
    values = dotenv_values(stream=StringIO(source), interpolate=False)
    if not values or any(key not in ALLOWED for key in values):
        raise ValueError("The .env file contains no settings or an unsupported setting.")
    if any(value is None or "${" in value or "\x00" in value for value in values.values()):
        raise ValueError("The .env file has an incomplete or interpolated value.")
    provider = (values.get("AI_PROVIDER") or "").lower().strip()
    if provider not in ("", "openai", "openrouter"):
        raise ValueError("AI_PROVIDER must be openai or openrouter.")
    if not provider:
        provider = "openrouter" if values.get("TEXT_ONLY", "").lower() in ("1", "true", "yes") else "openai"
    fake = values.get("FAKE_LLM", "").lower() in ("1", "true", "yes")
    key = values.get("OPENROUTER_API_KEY" if provider == "openrouter" else "OPENAI_API_KEY", "")
    if not fake and (not key or key.endswith("...")):
        raise ValueError(f"The .env file needs a valid {provider} API key.")
    speech = (values.get("TTS_PROVIDER") or "auto").lower().strip()
    if speech not in ("auto", "browser", "openai", "openrouter", "elevenlabs"):
        raise ValueError("TTS_PROVIDER is not supported.")
    if speech == "elevenlabs" and not (values.get("ELEVENLABS_API_KEY") and values.get("ELEVENLABS_VOICE_ID")):
        raise ValueError("ElevenLabs speech needs an API key and voice ID.")
    return provider


def install_environment(path: Path, content: bytes) -> str:
    provider = validate_environment(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="env-import-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return provider
