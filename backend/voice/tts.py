"""Text to speech, including sentence chunks for incremental playback."""
import base64
import hashlib
import os
import re

import config
from request_provider import current_provider
from tutor import llm

CACHE_DIR = config.AUDIO_CACHE_DIR


def sentences(text: str) -> list[str]:
    """Keep punctuation in each chunk; a short reply without punctuation is one chunk."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=\S)", text.strip()) if s.strip()]


def text_to_speech(text: str, language: str) -> bytes:
    instructions = (f"Speak in natural, warm, conversational {language}, like a supportive language tutor. "
                    "Use varied intonation and brief pauses between ideas. Articulate clearly without sounding mechanical.")
    return llm.synthesize(text, instructions=instructions)


def text_to_speech_b64(text: str, language: str) -> str:
    return base64.b64encode(text_to_speech(text, language)).decode("ascii")


def cached_tts_b64(text: str, language: str) -> str:
    """Same as text_to_speech_b64 but cached on disk. Use it for flashcards, which are replayed."""
    if current_provider.get() or os.getenv("VERCEL"):
        return text_to_speech_b64(text, language)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    model = (config.ELEVENLABS_TTS_MODEL if config.TTS_PROVIDER == "elevenlabs" else
             config.OPENROUTER_TTS_MODEL if config.TTS_PROVIDER == "openrouter" else config.TTS_MODEL)
    voice = config.ELEVENLABS_VOICE_ID if config.TTS_PROVIDER == "elevenlabs" else config.TTS_VOICE
    key = hashlib.sha1(f"{config.TTS_PROVIDER}|{model}|{language}|{voice}|{text}".encode()).hexdigest()
    path = CACHE_DIR / f"{key}.mp3"
    if not path.exists():
        path.write_bytes(text_to_speech(text, language))
    return base64.b64encode(path.read_bytes()).decode("ascii")
