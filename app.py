"""Vercel's FastAPI entry point; local development still uses backend/api.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))
from api import app  # noqa: E402
