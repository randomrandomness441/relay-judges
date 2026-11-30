"""Paths and environment. Everything has a keyless default."""
import os
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]


def _path(var: str, default: Path) -> Path:
    return Path(os.environ.get(var) or default).resolve()


SEED_DIR = _path("RELAY_SEED_DIR", _REPO / "seed")
WEB_DIR = _path("RELAY_WEB_DIR", _REPO / "frontend" / "dist")
DATA_DIR = _path("RELAY_DATA_DIR", _REPO / "data")
DOCS_DIR = _path("RELAY_DOCS_DIR", _REPO / "docs")


def live_url() -> str:
    """Where the full version runs, shown to people who start the app without a key."""
    url = env("RELAY_LIVE_URL")
    return url if url.startswith(("https://", "http://")) else ""


def env(name: str) -> str:
    """An env var, treating blanks and the .env.example placeholders as unset."""
    value = (os.environ.get(name) or "").strip()
    return "" if value.startswith("your-") else value
