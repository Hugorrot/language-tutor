"""The ONLY file that calls the OpenAI API.

Everything else imports these functions, so changing a model or provider is a one-line
change in config.py, and all API usage can be logged in one place.

Usage and cost: every call is recorded (tokens, or characters for text to speech) in memory and in
data/usage.jsonl. usage_mark() / usage_since(mark) give the totals for a stretch of work (a turn, a
session, a test case); the cost uses config.PRICES_PER_1M and is None while a price is missing.
"""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from pathlib import Path

from openai import OpenAI

import config
from request_provider import current_provider
from tutor import fake_llm

_client: OpenAI | None = None
_chat_client: OpenAI | None = None


def chat_client() -> OpenAI:
    global _chat_client
    selected = current_provider.get()
    if selected:
        return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=selected.key) if selected.name == "openrouter" else OpenAI(api_key=selected.key)
    if config.TEXT_ONLY and not config.FAKE_LLM:
        if not config.OPENROUTER_API_KEY:
            raise RuntimeError("OPENROUTER_API_KEY is missing. Set it in backend/.env for text-only mode.")
        if _chat_client is None:
            _chat_client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=config.OPENROUTER_API_KEY)
        return _chat_client
    return client()


def client() -> OpenAI:
    global _client
    selected = current_provider.get()
    if selected and selected.name == "openai":
        return OpenAI(api_key=selected.key)
    if _client is None:
        if not config.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is missing. Copy backend/.env.example to backend/.env and add the key.")
        _client = OpenAI(api_key=config.OPENAI_API_KEY)
    return _client


def load_prompt(name: str, /, **variables) -> str:
    """Read prompts/<name>.md and fill {placeholders}. Use {{ and }} for literal braces."""
    text = (config.PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    return text.format(**variables)


def call_llm(messages: list[dict], model: str | None = None, json_mode: bool = False) -> str:
    """Chat completion. `messages` = [{"role": "system"|"user"|"assistant", "content": "..."}]."""
    selected = current_provider.get()
    if config.FAKE_LLM and not selected:
        answer = fake_llm.chat(messages, json_mode=json_mode)
        _record_estimate("chat", "".join(m["content"] for m in messages), answer)
        return answer
    default_model = "openrouter/free" if selected and selected.name == "openrouter" else "gpt-4o-mini" if selected else config.LLM_MODEL
    kwargs = {"model": model or default_model, "messages": messages}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = chat_client().chat.completions.create(**kwargs)
    usage = getattr(resp, "usage", None)
    _record("chat", kwargs["model"], getattr(usage, "prompt_tokens", 0) or 0,
            getattr(usage, "completion_tokens", 0) or 0)
    return resp.choices[0].message.content or ""


def call_llm_json(messages: list[dict], model: str | None = None) -> dict:
    """Chat completion that must return a JSON object. Retries once if the JSON is invalid."""
    for attempt in range(2):
        raw = call_llm(messages, model=model, json_mode=True)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            if attempt == 1:
                raise
            messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": "That was not valid JSON. Return only the JSON object."},
            ]
    return {}


def transcribe(audio_bytes: bytes, filename: str, language_code: str | None = None,
               prompt: str | None = None) -> str:
    """Speech to text. prompt: context for the transcription model (see voice/asr.py)."""
    selected = current_provider.get()
    if config.FAKE_LLM and not selected:
        text = fake_llm.transcribe()
        _record_estimate("asr", "", text)
        return text
    router = config.TEXT_ONLY and config.OPENROUTER_VOICE and not selected
    if (config.TEXT_ONLY and not selected) and not router or (selected and selected.name == "openrouter"):
        raise RuntimeError("Speech transcription is unavailable in text-only mode; use browser recognition or type.")
    model = config.OPENROUTER_ASR_MODEL if router else config.ASR_MODEL
    kwargs = {"model": model, "file": (filename, audio_bytes)}
    if language_code:
        kwargs["language"] = language_code
    if prompt:
        kwargs["prompt"] = prompt
    resp = (chat_client() if router else client()).audio.transcriptions.create(**kwargs)
    usage = getattr(resp, "usage", None)    # token usage is reported by the gpt-4o-*-transcribe models
    _record("asr", model, getattr(usage, "input_tokens", 0) or 0,
            getattr(usage, "output_tokens", 0) or 0)
    return resp.text.strip()


def synthesize(text: str, instructions: str | None = None) -> bytes:
    """Text to speech. Returns MP3 bytes (empty in offline mode: the frontend then plays nothing)."""
    selected = current_provider.get()
    if config.FAKE_LLM and not selected:
        _record("tts", "fake", chars=len(text), estimated=True)
        return b""
    if (selected and selected.name == "openrouter") or (not selected and config.TTS_PROVIDER == "browser"):
        return b""  # real chat, no paid TTS; learner can read the response
    if not selected and config.TTS_PROVIDER == "elevenlabs":
        if not config.ELEVENLABS_API_KEY or not config.ELEVENLABS_VOICE_ID:
            raise RuntimeError("Set ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID in backend/.env.")
        request = Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{config.ELEVENLABS_VOICE_ID}?output_format=mp3_44100_128",
            data=json.dumps({"text": text, "model_id": config.ELEVENLABS_TTS_MODEL}).encode("utf-8"),
            headers={"xi-api-key": config.ELEVENLABS_API_KEY, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=30) as response:
                audio = response.read()
        except HTTPError as exc:
            try:
                status = json.load(exc).get("detail", {}).get("status")
            except (ValueError, AttributeError, OSError):
                status = None
            if status == "quota_exceeded":
                raise RuntimeError("ElevenLabs API key has no available credit quota. Edit its credit limit under Developers > API Keys.") from exc
            raise RuntimeError(f"ElevenLabs speech failed (HTTP {exc.code}); check the key, voice ID and free credits.") from exc
        except URLError as exc:
            raise RuntimeError("ElevenLabs speech could not be reached.") from exc
        _record("tts", config.ELEVENLABS_TTS_MODEL, chars=len(text))
        return audio
    router = not selected and config.TTS_PROVIDER == "openrouter"
    model = config.OPENROUTER_TTS_MODEL if router else config.TTS_MODEL
    _record("tts", model, chars=len(text))
    kwargs = {"model": model, "voice": config.TTS_VOICE, "input": text, "response_format": "mp3"}
    if instructions and not router and model.startswith("gpt-4o-mini-tts"):
        kwargs["instructions"] = instructions   # supported by the gpt-4o-mini-tts family
    resp = (chat_client() if router else client()).audio.speech.create(**kwargs)
    return resp.content


def embed(texts: list[str]) -> list[list[float]]:
    """Embedding vectors for the memory (vector DB). One API call for the whole list."""
    if not texts:
        return []
    selected = current_provider.get()
    if config.FAKE_LLM and not selected:
        _record_estimate("embedding", "".join(texts), "")
        return fake_llm.embed(texts)
    if (selected and selected.name == "openrouter") or (config.TEXT_ONLY and not selected):
        _record_estimate("embedding", "".join(texts), "")
        return fake_llm.embed(texts)  # local vectors; separate DB from real OpenAI embeddings
    resp = client().embeddings.create(model=config.EMBEDDING_MODEL, input=texts)
    _record("embedding", config.EMBEDDING_MODEL, getattr(getattr(resp, "usage", None), "prompt_tokens", 0) or 0)
    return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]


# ---------------- Usage and cost ----------------

_usage: list[dict] = []   # every call made by this process, oldest first


def _cost(model: str, input_tokens: int, output_tokens: int, chars: int) -> float | None:
    if model == "fake":
        return 0.0
    price = config.PRICES_PER_1M.get(model)
    if not price:
        return None
    return (input_tokens * price.get("input", 0) + output_tokens * price.get("output", 0)
            + chars * price.get("chars", 0)) / 1_000_000


def _record(kind: str, model: str, input_tokens: int = 0, output_tokens: int = 0, chars: int = 0,
            estimated: bool = False) -> None:
    entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": kind, "model": model,
             "input_tokens": input_tokens, "output_tokens": output_tokens, "chars": chars,
             "cost_usd": _cost(model, input_tokens, output_tokens, chars), "estimated": estimated}
    _usage.append(entry)
    try:
        config.USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with config.USAGE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except OSError:
        pass   # the log is a convenience: never fail a call because of it


def _record_estimate(kind: str, prompt: str, answer: str) -> None:
    """Offline mode: no real tokens, so estimate ~4 characters per token (cost 0)."""
    _record(kind, "fake", -(-len(prompt) // 4), -(-len(answer) // 4), estimated=True)


def usage_mark() -> int:
    """Remember where we are; pass the result to usage_since() later."""
    return len(_usage)


def usage_since(mark: int = 0) -> dict:
    """Totals of the calls made after `mark`. cost_usd is None if any model has no price in config."""
    calls = _usage[mark:]
    costs = [c["cost_usd"] for c in calls]
    by_kind: dict[str, int] = {}
    for c in calls:
        by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1
    return {
        "calls": len(calls),
        "by_kind": by_kind,
        "input_tokens": sum(c["input_tokens"] for c in calls),
        "output_tokens": sum(c["output_tokens"] for c in calls),
        "tts_chars": sum(c["chars"] for c in calls),
        "cost_usd": None if any(x is None for x in costs) else round(sum(costs), 6),
        "estimated": any(c["estimated"] for c in calls),
    }


class Timer:
    """with Timer() as t: ...  then t.ms"""
    def __enter__(self):
        self._start = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.ms = int((time.perf_counter() - self._start) * 1000)
