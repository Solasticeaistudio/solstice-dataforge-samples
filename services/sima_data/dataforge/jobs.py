"""Append-only DataForge generation job log."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


JsonDict = dict[str, Any]


def default_jobs_path(root: str | Path) -> Path:
    return Path(root).resolve() / "jobs" / "dataforge_jobs.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_job_id() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"job_{timestamp}_{uuid.uuid4().hex[:8]}"


class DataForgeJobStore:
    """Append-only JSONL store for generation job events."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).resolve()

    def start(self, generator_id: str, config: JsonDict) -> JsonDict:
        now = utc_now()
        event = {
            "job_id": new_job_id(),
            "event": "started",
            "status": "started",
            "generator_id": generator_id,
            "config": config,
            "created_at": now,
            "updated_at": now,
        }
        self.append(event)
        return event

    def complete(
        self,
        job_id: str,
        result: JsonDict,
        validation: JsonDict | None = None,
        package_validation: JsonDict | None = None,
    ) -> JsonDict:
        event = {
            "job_id": job_id,
            "event": "completed",
            "status": "completed",
            "updated_at": utc_now(),
            "result": result,
            "validation": validation or {},
            "package_validation": package_validation or {},
        }
        self.append(event)
        return event

    def fail(self, job_id: str, error: str) -> JsonDict:
        event = {
            "job_id": job_id,
            "event": "failed",
            "status": "failed",
            "updated_at": utc_now(),
            "error": error,
        }
        self.append(event)
        return event

    def append(self, event: JsonDict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")

    def events(self) -> list[JsonDict]:
        if not self.path.exists():
            return []

        records = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    records.append(json.loads(stripped))
                except json.JSONDecodeError as exc:
                    records.append(
                        {
                            "job_id": f"invalid_line_{line_number}",
                            "event": "invalid",
                            "status": "failed",
                            "updated_at": "",
                            "error": f"invalid JSONL at line {line_number}: {exc}",
                        }
                    )
        return records

    def latest_jobs(self, limit: int | None = None) -> list[JsonDict]:
        latest: dict[str, JsonDict] = {}
        starts: dict[str, JsonDict] = {}
        for event in self.events():
            job_id = str(event.get("job_id", ""))
            if not job_id:
                continue
            if event.get("event") == "started":
                starts[job_id] = event
            merged = dict(starts.get(job_id, {}))
            merged.update(event)
            if "created_at" not in merged and job_id in starts:
                merged["created_at"] = starts[job_id].get("created_at")
            if "generator_id" not in merged and job_id in starts:
                merged["generator_id"] = starts[job_id].get("generator_id")
            if "config" not in merged and job_id in starts:
                merged["config"] = starts[job_id].get("config")
            latest[job_id] = merged

        jobs = sorted(latest.values(), key=lambda item: str(item.get("updated_at", "")), reverse=True)
        if limit is not None:
            return jobs[:limit]
        return jobs

    def show(self, job_id: str) -> JsonDict:
        events = [event for event in self.events() if event.get("job_id") == job_id]
        if not events:
            raise KeyError(f"unknown job_id: {job_id}")
        latest = self.latest_for_events(events)
        return {"job": latest, "events": events}

    @staticmethod
    def latest_for_events(events: list[JsonDict]) -> JsonDict:
        merged: JsonDict = {}
        for event in events:
            merged.update(event)
            if event.get("event") == "started":
                merged.setdefault("created_at", event.get("created_at"))
                merged.setdefault("generator_id", event.get("generator_id"))
                merged.setdefault("config", event.get("config"))
        return merged
