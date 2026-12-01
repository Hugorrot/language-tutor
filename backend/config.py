"""Central settings. Change models and defaults here, not in the code."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
AI_PROVIDER = os.getenv("AI_PROVIDER", "").strip().lower()
if AI_PROVIDER and AI_PROVIDER not in ("openai", "openrouter"):
    raise ValueError("AI_PROVIDER must be openai or openrouter")
# AI_PROVIDER takes precedence over the legacy TEXT_ONLY switch.
TEXT_ONLY = AI_PROVIDER == "openrouter" if AI_PROVIDER else os.getenv("TEXT_ONLY", "0").strip().lower() in ("1", "true", "yes")
OPENROUTER_VOICE = os.getenv("OPENROUTER_VOICE", "0").strip().lower() in ("1", "true", "yes")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "")
ELEVENLABS_TTS_MODEL = os.getenv("ELEVENLABS_TTS_MODEL", "eleven_flash_v2_5")
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "auto").strip().lower()
if TTS_PROVIDER not in ("auto", "browser", "openai", "openrouter", "elevenlabs"):
    raise ValueError("TTS_PROVIDER must be auto, browser, openai, openrouter, or elevenlabs")
if TTS_PROVIDER == "auto":
    TTS_PROVIDER = ("openai" if not TEXT_ONLY else "elevenlabs" if ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID
                    else "openrouter" if OPENROUTER_VOICE else "browser")
OPENROUTER_ASR_MODEL = os.getenv("OPENROUTER_ASR_MODEL", "openai/whisper-1")
OPENROUTER_TTS_MODEL = os.getenv("OPENROUTER_TTS_MODEL", "openai/gpt-4o-mini-tts-2025-12-15")

# Offline mode: FAKE_LLM=1 replaces every OpenAI call with canned, rule-based answers
# (tutor/fake_llm.py). No key needed and no cost: it tests the plumbing, not the tutor's quality.
# It uses its own database and vector DB in data/fake/, so fake data never mixes with real data.
FAKE_LLM = os.getenv("FAKE_LLM", "0").strip().lower() in ("1", "true", "yes")

# Models. Verify the current names in the OpenAI docs on day 1:
# audio model names change often, and some are scheduled for retirement.
LLM_MODEL = (os.getenv("OPENROUTER_LLM_MODEL", os.getenv("LLM_MODEL", "openrouter/free")) if TEXT_ONLY
             else os.getenv("OPENAI_LLM_MODEL", "gpt-4o-mini" if AI_PROVIDER == "openai" else os.getenv("LLM_MODEL", "gpt-6-luna")))
EVAL_COMPARISON_MODEL = os.getenv("EVAL_COMPARISON_MODEL", "gpt-6-sol")  # larger model, eval only
ASR_MODEL = os.getenv("ASR_MODEL", "gpt-4o-mini-transcribe")
TTS_MODEL = os.getenv("TTS_MODEL", "gpt-4o-mini-tts")
TTS_VOICE = os.getenv("TTS_VOICE", "alloy" if TTS_PROVIDER == "openrouter" else "marin")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")   # memory / vector DB

# Prices in USD per 1 million tokens ("chars": per 1 million characters, for text to speech).
# Used only to estimate cost in tutor/llm.py (usage_since) and data/usage.jsonl. Copy them from
# the OpenAI pricing page; a model without a price is still counted in tokens, with cost "unknown".
PRICES_PER_1M: dict[str, dict[str, float]] = {
    "gpt-6-luna": {"input": 0.1, "output": 0.5},
    "gpt-6-sol": {"input": 2, "output": 10},
    "gpt-4o-mini-transcribe": {"input": 1.25, "output": 5},
    "gpt-4o-mini-tts": {"chars": 16.95},
    "text-embedding-3-small": {"input": 0.02},
}

# Languages
DEFAULT_TARGET_LANGUAGE = "Italian"
DEFAULT_EXPLANATION_LANGUAGE = "English"
SUPPORTED_LANGUAGES = {
    # display name -> ISO 639-1 code (used as a hint for speech-to-text)
    "Italian": "it",
    "Spanish": "es",
    "French": "fr",
    "English": "en",
    "German": "de",
    "Portuguese": "pt",
}

# CEFR levels, lowest first. The level is stored per language (learner_levels).
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
# Level up (analysis/placement.py): the model proposes, code decides, the learner confirms.
# A step up is suggested only when ALL of these hold at the current level:
LEVEL_UP_MIN_SESSIONS = 3        # finished sessions at this level (then again every 3 sessions if declined)
LEVEL_UP_MIN_REVIEWS = 5         # flashcard answers at this level...
LEVEL_UP_MIN_ACCURACY = 0.75     # ...rated Good or Easy at least this often
# ...and the LLM's estimate of the last sessions (prompts/placement.md) is above the current level.

# Tutor behaviour
MAX_TUTOR_SENTENCES = 3          # short replies = lower latency and cost
MAX_ERRORS_IN_SUMMARY = 5
MAX_PLANNER_TARGETS = 6

# Memory (vector DB, see memory/)
# "vector": concept grouping + retrieved memories in the tutor prompt (the full system)
# "sql":    old behaviour, kept as an evaluation baseline: last-session summary only,
#           weak points grouped by the exact rule text
# "none":   no targets and no memory at all (lower baseline)
MEMORY_MODE = os.getenv("MEMORY_MODE", "vector")
# Two errors belong to the same "concept" (same recurring mistake), decided on the cosine similarity
# of their embeddings:  below LOW -> different;  LOW..HIGH -> doubtful, an LLM decides;  HIGH or more -> same.
# Similarity alone (one threshold, best F1 = 0.83 at 0.50) merged unrelated mistakes that share words
# ("sport games -> sports games" with "capitalize the names of games", 0.53). See eval/eval_concepts.py.
CONCEPT_SIMILARITY_LOW = float(os.getenv("CONCEPT_SIMILARITY_LOW", "0.45"))
CONCEPT_SIMILARITY_HIGH = float(os.getenv("CONCEPT_SIMILARITY_HIGH", "0.65"))
MEMORY_TOP_K = 3                 # past memories added to the tutor prompt
MEMORY_MIN_SIMILARITY = 0.50     # below this a memory is not related enough to show the tutor (tuned with eval_retrieval.py: 0 false memories)
MIN_TURNS_FOR_FIXED = 4          # a session needs this many learner turns before it can count towards "fixed"
FIXED_AFTER_CLEAN_SESSIONS = 2   # targeted sessions without the mistake before it is marked fixed
RETRIEVE_EACH_TURN = True        # also retrieve with the learner's latest message (costs ~1 embedding call per turn)

# Paths
DATA_DIR = BASE_DIR / "data" / ("fake" if FAKE_LLM else "text_only" if TEXT_ONLY else "")
DB_PATH = DATA_DIR / "tutor.db"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "0").strip().lower() in ("1", "true", "yes")
APPROVAL_REQUIRED = os.getenv("APPROVAL_REQUIRED", "0").strip().lower() in ("1", "true", "yes")
ADMIN_ENABLED = os.getenv("ADMIN_ENABLED", "0").strip().lower() in ("1", "true", "yes")
if AUTH_ENABLED and (not DATABASE_URL or not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY):
    raise ValueError("AUTH_ENABLED requires DATABASE_URL, SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY")
if APPROVAL_REQUIRED and not AUTH_ENABLED:
    raise ValueError("APPROVAL_REQUIRED requires AUTH_ENABLED=1")
if ADMIN_ENABLED and not APPROVAL_REQUIRED:
    raise ValueError("ADMIN_ENABLED requires APPROVAL_REQUIRED=1")
if os.getenv("VERCEL") and not AUTH_ENABLED:
    raise ValueError("Public deployment requires AUTH_ENABLED=1")
if os.getenv("VERCEL") and not APPROVAL_REQUIRED:
    raise ValueError("Public deployment requires APPROVAL_REQUIRED=1")
CHROMA_DIR = DATA_DIR / "chroma"
AUDIO_CACHE_DIR = DATA_DIR / "audio_cache"
USAGE_LOG = DATA_DIR / "usage.jsonl"     # one line per API call (tokens, estimated cost), see tutor/llm.py
PROMPTS_DIR = BASE_DIR / "prompts"
FRONTEND_DIR = BASE_DIR.parent / "frontend"
