"""Text to speech, including sentence chunks for incremental playback."""
import base64
import hashlib
import re

import config
from tutor import llm

CACHE_DIR = config.AUDIO_CACHE_DIR


def sentences(text: str) -> list[str]:
    """Keep punctuation in each chunk; a short reply without punctuation is one chunk."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=\S)", text.strip()) if s.strip()]


def text_to_speech(text: str, language: str) -> bytes:
    instructions = f"Speak clear, natural {language} at a slightly slow pace for a language learner."
    return llm.synthesize(text, instructions=instructions)


def text_to_speech_b64(text: str, language: str) -> str:
    return base64.b64encode(text_to_speech(text, language)).decode("ascii")


def cached_tts_b64(text: str, language: str) -> str:
    """Same as text_to_speech_b64 but cached on disk. Use it for flashcards, which are replayed."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    model = config.OPENROUTER_TTS_MODEL if config.TEXT_ONLY and config.OPENROUTER_VOICE else config.TTS_MODEL
    key = hashlib.sha1(f"{model}|{language}|{config.TTS_VOICE}|{text}".encode()).hexdigest()
    path = CACHE_DIR / f"{key}.mp3"
    if not path.exists():
        path.write_bytes(text_to_speech(text, language))
    return base64.b64encode(path.read_bytes()).decode("ascii")
