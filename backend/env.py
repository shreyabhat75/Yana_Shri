import os
from pathlib import Path

from dotenv import load_dotenv


_CANDIDATE_ENV_FILES = (
    Path(__file__).resolve().parent.parent / ".env",
    Path(__file__).resolve().parent.parent.parent / ".env",
    Path(__file__).resolve().parent / ".env",
)


# Common alternative names the user might use.
_API_KEY_ALIASES = {
    "GEMINI_API_KEY",
    "GOOGLE_GEMINI_API",
    "GOOGLE_API_KEY",
    "GOOGLE_GEMINI_API_KEY",
}


def _normalize_keys():
    env = os.environ
    value = None
    for key in _API_KEY_ALIASES:
        v = env.get(key)
        if v and v.strip():
            value = v.strip() if value is None else value
    if value and not env.get("GEMINI_API_KEY"):
        env["GEMINI_API_KEY"] = value


def load_env():
    for path in _CANDIDATE_ENV_FILES:
        if path.is_file():
            load_dotenv(path, override=False)
    _normalize_keys()
    return os.environ
