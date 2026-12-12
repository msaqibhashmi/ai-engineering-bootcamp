"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    # Empty means "DEFAULT_MODEL if available, else the cheapest enabled model".
    default_model: str = ""
    # Shared secret between the web server and this API. Empty disables auth (local dev only).
    access_token: str = ""
    rate_limit_per_minute: int = 30

    @property
    def providers(self) -> frozenset[str]:
        """Providers that have an API key."""
        keys = {
            "gemini": self.gemini_api_key,
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
        }
        return frozenset(name for name, key in keys.items() if key)

    @classmethod
    def from_env(cls) -> "Settings":
        # For local runs; in containers the variables come from the runtime instead.
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
            # GEMINI_MODEL is the pre-multi-provider name, still honored.
            default_model=(os.getenv("DEFAULT_MODEL") or os.getenv("GEMINI_MODEL") or "").strip(),
            access_token=os.getenv("API_ACCESS_TOKEN", ""),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MIN", "30")),
        )
