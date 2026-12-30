import json
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from uuid import uuid4


class Trace:
    def __init__(self):
        self.id = uuid4().hex
        self.start = monotonic()
        self.events = []

    def log(self, event, **fields):
        self.events.append(
            dict(
                event=event,
                utc=datetime.now(UTC).isoformat(),
                ms=round((monotonic() - self.start) * 1000),
                **fields,
            )
        )

    def save(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.id}.json"
        path.write_text(
            json.dumps({"run_id": self.id, "events": self.events}, default=str, indent=2),
            encoding="utf8",
        )
        return path
