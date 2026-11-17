"""CX-17 · Every setting comes from an environment variable, with a safe default.

| Variable                | Default      | What it does                                                                  |
|-------------------------|--------------|-------------------------------------------------------------------------------|
| CORTEXHR_ENV            | development  | shown in /v1/health; "production" on the live service                         |
| CORTEXHR_HR_URL         | in-process   | the HR system the chat calls: the mock inside the API, or a URL               |
| CORTEXHR_TODAY          | (real date)  | the chat's "today"; the demo data ends in October 2026, so the live service pins 2026-10-30 |
| CORTEXHR_LOG_LEVEL      | info         | debug / info / warning / error                                                |
| CORTEXHR_CORS_ORIGINS   | *            | which web pages may call the API from a browser (comma-separated)             |
| CORTEXHR_MAX_SESSIONS   | 1000         | chat conversations kept in memory before the oldest is dropped                |
| CORTEXHR_THREADS        | 40           | requests computed at the same time; the rest wait their turn (the free plan uses 2, see the CX-17 load test) |
| PORT                    | 10000        | set by the host (Render); used by the start command in the Dockerfile         |

None of these is a secret: the API has no database, no paid keys and no passwords. If a secret is ever needed, it
is typed into the host's dashboard (Render: Environment) and marked `sync: false` in render.yaml, never committed.
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from datetime import date

LOG_LEVELS = ("debug", "info", "warning", "error")


@dataclass(frozen=True)
class Settings:
    env: str = "development"
    hr_url: str = "in-process"
    today: str | None = None
    log_level: str = "info"
    cors_origins: tuple[str, ...] = ("*",)
    max_sessions: int = 1000
    threads: int = 40

    def today_date(self) -> date | None:
        return date.fromisoformat(self.today) if self.today else None

    def public(self) -> dict:
        """All settings, for /v1/health: none of them is secret."""
        return asdict(self) | {"cors_origins": list(self.cors_origins)}


def load_settings(environ: dict | None = None) -> Settings:
    """Read the CORTEXHR_* variables. A bad value stops the API at start-up with a clear message,
    instead of a confusing error on the first request."""
    e = os.environ if environ is None else environ
    level = e.get("CORTEXHR_LOG_LEVEL", "info").strip().lower()
    if level not in LOG_LEVELS:
        raise ValueError(f"CORTEXHR_LOG_LEVEL must be one of {', '.join(LOG_LEVELS)}, not {level!r}")
    today = e.get("CORTEXHR_TODAY", "").strip() or None
    if today:
        date.fromisoformat(today)                        # ValueError for anything that is not YYYY-MM-DD
    sessions = e.get("CORTEXHR_MAX_SESSIONS", "1000").strip()
    if not sessions.isdigit() or int(sessions) < 1:
        raise ValueError(f"CORTEXHR_MAX_SESSIONS must be a whole number above 0, not {sessions!r}")
    threads = e.get("CORTEXHR_THREADS", "40").strip()
    if not threads.isdigit() or not 1 <= int(threads) <= 200:
        raise ValueError(f"CORTEXHR_THREADS must be a whole number from 1 to 200, not {threads!r}")
    origins = tuple(o.strip() for o in e.get("CORTEXHR_CORS_ORIGINS", "*").split(",") if o.strip()) or ("*",)
    return Settings(env=e.get("CORTEXHR_ENV", "development").strip() or "development",
                    hr_url=e.get("CORTEXHR_HR_URL", "in-process").strip() or "in-process",
                    today=today, log_level=level, cors_origins=origins, max_sessions=int(sessions), threads=int(threads))
