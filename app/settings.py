"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    default_model: str = DEFAULT_MODEL
    # Shared secret between the web server and this API. Empty disables auth (local dev only).
    access_token: str = ""
    rate_limit_per_minute: int = 30

    @classmethod
    def from_env(cls) -> "Settings":
        # For local runs; in containers the variables come from the runtime instead.
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            default_model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
            access_token=os.getenv("API_ACCESS_TOKEN", ""),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MIN", "30")),
        )
