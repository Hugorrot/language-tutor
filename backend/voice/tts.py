"""Text to speech, including sentence chunks for incremental playback."""
import base64
import contextvars
import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Iterator

import config
from request_provider import current_provider
from tutor import llm

CACHE_DIR = config.AUDIO_CACHE_DIR
_pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="tts")


def _submit(fn, *args):
    """Run fn in the speech pool with this request's context (the learner's own API key, if any)."""
    return _pool.submit(contextvars.copy_context().run, fn, *args)


def sentences(text: str) -> list[str]:
    """Keep punctuation in each chunk; a short reply without punctuation is one chunk."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=\S)", text.strip()) if s.strip()]


def text_to_speech(text: str, language: str) -> bytes:
    instructions = (f"Speak in natural, warm, conversational {language}, like a supportive language tutor. "
                    "Use varied intonation and brief pauses between ideas. Articulate clearly without sounding mechanical.")
    return llm.synthesize(text, instructions=instructions)


def text_to_speech_b64(text: str, language: str) -> str:
    return base64.b64encode(text_to_speech(text, language)).decode("ascii")


def speech_chunks(text: str, language: str, deadline: float | None = None) -> Iterator[tuple[str, str | None]]:
    """(sentence, audio_b64) in order, for a reply played sentence by sentence.

    All sentences are synthesised at the same time, so the next one is usually ready when the previous
    one has finished playing (one after the other, a slow sentence left a silence after every full stop).
    A sentence not ready `deadline` seconds after it is needed comes back as None: the browser reads it
    instead. On 2 December single requests sometimes took 16-60 s, which left the learner waiting in
    silence. A provider error is raised as before, so the caller can report it."""
    deadline = config.TTS_SENTENCE_TIMEOUT if deadline is None else deadline
    parts = sentences(text) or [text]
    futures = [_submit(text_to_speech_b64, part, language) for part in parts]
    for part, future in zip(parts, futures):
        try:
            yield part, future.result(timeout=deadline)
        except FutureTimeout:
            yield part, None


def opening_speech_b64(text: str, language: str) -> str:
    """The session's first line, or "" if it is not ready within the deadline (the browser reads it)."""
    try:
        return _submit(text_to_speech_b64, text, language).result(timeout=config.TTS_SENTENCE_TIMEOUT)
    except FutureTimeout:
        return ""


def cached_tts_b64(text: str, language: str) -> str:
    """Same as text_to_speech_b64 but cached on disk. Use it for flashcards, which are replayed."""
    if current_provider.get():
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
