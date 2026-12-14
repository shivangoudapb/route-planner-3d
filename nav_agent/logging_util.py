from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class EventLog:
    def __init__(self, log_dir: Path | None = None) -> None:
        self.log_dir = log_dir
        self.events: list[dict[str, Any]] = []
        if log_dir:
            log_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            self._file = log_dir / f"run_{ts}.jsonl"
        else:
            self._file = None

    def emit(self, event_type: str, **payload: Any) -> None:
        row = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": event_type,
            **payload,
        }
        self.events.append(row)
        if self._file:
            with self._file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")

    @property
    def log_path(self) -> Path | None:
        return self._file