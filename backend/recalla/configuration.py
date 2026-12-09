import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from django.conf import settings

CLOUD = ("gemini", "groq")
PROVIDERS = (*CLOUD, "ollama")
MODES = {
    "rules": (),
    "cloud": CLOUD,
    "local": ("ollama",),
    "hybrid": PROVIDERS,
}


def flag(name, default=False):
    return os.environ.get(name, str(default)).lower() in {"true", "1"}


def number(name, default, low, high):
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        return default
    return value if low <= value <= high else default


def load_environment():
    return {
        "enabled": flag("RECALLA_ENABLED", True),
        "mode": os.environ.get("RECALLA_MODE", "rules").strip().lower(),
        "primary": os.environ.get("RECALLA_PRIMARY_PROVIDER", "gemini").strip().lower(),
        "secondary": os.environ.get("RECALLA_SECONDARY_PROVIDER", "").strip().lower(),
        "cloud_allowed": flag("RECALLA_EXTERNAL_ALLOWED"),
        "gemini_key": os.environ.get("GEMINI_API_KEY", "").strip(),
        "gemini_model": os.environ.get("GEMINI_MODEL", "").strip(),
        "groq_key": os.environ.get("GROQ_API_KEY", "").strip(),
        "groq_model": os.environ.get("GROQ_MODEL", "").strip(),
        "ollama_enabled": flag("OLLAMA_ENABLED"),
        "ollama_url": os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip(),
        "ollama_model": os.environ.get("OLLAMA_MODEL", "").strip(),
        "timeout": number("RECALLA_TIMEOUT_SECONDS", 20, 2, 45),
        "max_input": number("RECALLA_MAX_INPUT_CHARS", 1600, 200, 4000),
        "output_tokens": number("RECALLA_MAX_OUTPUT_TOKENS", 700, 150, 1600),
        "history_turns": number("RECALLA_HISTORY_TURNS", 3, 0, 6),
        "context_chars": number("RECALLA_CONTEXT_CHARS", 5000, 1000, 9000),
        "user_minute": number("RECALLA_USER_PER_MINUTE", 4, 1, 60),
        "user_day": number("RECALLA_USER_PER_DAY", 18, 1, 200),
        "global_day": number("RECALLA_GLOBAL_PER_DAY", 120, 1, 10000),
        "concurrent": number("RECALLA_CONCURRENT_REQUESTS", 2, 1, 12),
    }


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    model: str
    key: str = field(default="", repr=False)
    base_url: str = field(default="", repr=False)

    @property
    def mode(self):
        return "local" if self.name == "ollama" else "cloud"


@dataclass(frozen=True)
class Config:
    enabled: bool = True
    mode: str = "rules"
    primary: str = "gemini"
    secondary: str = ""
    cloud_allowed: bool = False
    gemini_key: str = field(default="", repr=False)
    gemini_model: str = ""
    groq_key: str = field(default="", repr=False)
    groq_model: str = ""
    ollama_enabled: bool = False
    ollama_url: str = field(default="http://127.0.0.1:11434", repr=False)
    ollama_model: str = ""
    timeout: int = 20
    max_input: int = 1600
    output_tokens: int = 700
    history_turns: int = 3
    context_chars: int = 5000
    user_minute: int = 4
    user_day: int = 18
    global_day: int = 120
    concurrent: int = 2

    def providers(self):
        if not self.enabled:
            return ()
        order = (self.primary, self.secondary) if self.mode != "local" else ("ollama",)
        allowed = MODES.get(self.mode, ())
        entries = []
        for name in dict.fromkeys(order):
            if name not in allowed:
                continue
            if name == "ollama":
                if (
                    self.ollama_enabled
                    and valid_model(self.ollama_model)
                    and not re.search(r"(?:^|[-:/])cloud(?:$|[-:/])", self.ollama_model, re.I)
                    and valid_ollama(self.ollama_url)
                ):
                    entries.append(
                        ProviderConfig(name, self.ollama_model, base_url=self.ollama_url)
                    )
            elif self.cloud_allowed:
                key, model = getattr(self, f"{name}_key"), getattr(self, f"{name}_model")
                if valid_key(key) and valid_model(model, gemini=name == "gemini"):
                    entries.append(ProviderConfig(name, model, key=key))
        return tuple(entries)


def valid_key(key):
    return bool(key) and key.isascii() and not any(char.isspace() or ord(char) < 32 for char in key)


def valid_model(model, *, gemini=False):
    return (
        re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}" if gemini else r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,119}",
            model,
        )
        is not None
    )


def valid_ollama(url):
    # HTTP is suitable for the loopback default. Remote/self-hosted endpoints require TLS.
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return (
        parts.hostname is not None
        and not any(char.isspace() or ord(char) < 32 for char in url)
        and (
            parts.scheme == "https"
            or (parts.scheme == "http" and parts.hostname in {"127.0.0.1", "::1", "localhost"})
        )
        and parts.username is None
        and parts.password is None
        and parts.path in ("", "/")
        and not parts.query
        and not parts.fragment
        and port != 0
    )


def configuration():
    return Config(**getattr(settings, "RECALLA", {}))
