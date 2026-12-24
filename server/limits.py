"""Limits on filter runs, as in bayesian-local-projections (values: config.ini).

* RateLimiter: runs per visitor per hour.
* UsageBudget: run time per day and month for all visitors together, which keeps
  the cost inside Cloud Run's free tier. With USAGE_DIR set (a bucket mounted on
  every instance) each instance writes only its own file and checks add them up.
* RunSlot: one run at a time per process, because R can't do more.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger(__name__)

OTHER_INSTANCES_REFRESH_SECONDS = 30
PARALLEL_READS = 16


@dataclass(frozen=True)
class _OtherInstances:
    """The other instances' seconds for one UTC day and month, as last read."""
    read_at: float  # time.monotonic()
    day: str
    month: str
    day_seconds: float
    month_seconds: float


def _blank() -> dict:
    return {"day": "", "day_seconds": 0.0, "month": "", "month_seconds": 0.0}


def _until(now: datetime, nxt: datetime) -> str:
    hours = (nxt - now).total_seconds() / 3600
    return "in under an hour" if hours < 1 else f"in about {round(hours)} hours"


def _read_state(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        log.warning("Could not read %s", path)
        return None


class UsageBudget:
    def __init__(self, per_day: int, per_month: int, directory: str | None = None, instance: str | None = None):
        self.per_day, self.per_month = per_day, per_month
        self.directory = Path(directory) if directory else None
        if self.directory:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
            except OSError:
                log.warning("Usage folder %s is not available (bucket not mounted?); counting in memory, "
                            "for this instance only", self.directory)
                self.directory = None
        # One file per instance start: Cloud Run's K_REVISION plus a random part.
        self.instance = instance or f"{os.environ.get('K_REVISION', 'local')}-{uuid.uuid4().hex[:8]}"
        self._lock = threading.Lock()
        self._own = _blank()
        self._others: _OtherInstances | None = None

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _roll(state: dict, now: datetime) -> dict:
        """Reset a state's totals at the start of each UTC day and month."""
        day, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
        if state["day"] != day:
            state.update(day=day, day_seconds=0.0)
        if state["month"] != month:
            state.update(month=month, month_seconds=0.0)
        return state

    def _totals(self, now: datetime) -> tuple[float, float]:
        own = self._roll(self._own, now)
        if not self.directory:
            return own["day_seconds"], own["month_seconds"]
        others = self._others
        stale = (others is None or others.day != own["day"] or others.month != own["month"]
                 or time.monotonic() - others.read_at > OTHER_INSTANCES_REFRESH_SECONDS)
        if stale:
            others = self._others = self._read_other_instances(own["day"], own["month"])
        return own["day_seconds"] + others.day_seconds, own["month_seconds"] + others.month_seconds

    def _read_other_instances(self, day: str, month: str) -> _OtherInstances:
        day_seconds = month_seconds = 0.0
        try:
            paths = [p for p in self.directory.glob("*.json") if p.stem != self.instance]
        except OSError:
            log.warning("Could not list %s; counting this instance only", self.directory)
            paths = []
        # Each first read is a request to Cloud Storage, which adds up one at a time
        with ThreadPoolExecutor(PARALLEL_READS) as pool:
            states = list(pool.map(_read_state, paths))
        for path, state in zip(paths, states):
            if state is None:
                continue
            if state.get("month") == month:
                month_seconds += state.get("month_seconds", 0.0)
                if state.get("day") == day:
                    day_seconds += state.get("day_seconds", 0.0)
            elif state.get("month", "") < month:
                try:  # from an earlier month: no longer counts
                    path.unlink()
                except OSError:
                    pass
        return _OtherInstances(time.monotonic(), day, month, day_seconds, month_seconds)

    def _save(self) -> None:
        if not self.directory:
            return
        try:
            tmp = self.directory / f"{self.instance}.tmp"
            tmp.write_text(json.dumps(self._own), encoding="utf-8")
            os.replace(tmp, self.directory / f"{self.instance}.json")
        except OSError:
            log.exception("Could not write the usage file for %s", self.instance)

    def check(self) -> str | None:
        """None if a new run may start, else the reason it may not."""
        with self._lock:
            now = self._now()
            day, month = self._totals(now)
        if self.per_month > 0 and month >= self.per_month:
            first = (now.replace(day=1) + timedelta(days=32)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            return ("The web tool has used its computing budget for this month. "
                    f"It resets on {first:%d %B} (00:00 UTC).")
        if self.per_day > 0 and day >= self.per_day:
            midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            return ("The web tool has used its computing budget for today. "
                    f"It resets at 00:00 UTC, {_until(now, midnight)}.")
        return None

    def record(self, seconds: float) -> None:
        with self._lock:
            own = self._roll(self._own, self._now())
            own["day_seconds"] += seconds
            own["month_seconds"] += seconds
            self._save()

    def snapshot(self) -> dict:
        with self._lock:
            day, month = self._totals(self._now())
        return {"day_seconds": round(day), "day_limit": self.per_day,
                "month_seconds": round(month), "month_limit": self.per_month}


class RateLimiter:
    def __init__(self, per_hour: int):
        self.per_hour = per_hour
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client: str) -> tuple[bool, int]:
        """Record a request; returns (allowed, seconds until the next slot)."""
        if self.per_hour <= 0:
            return True, 0
        now = time.monotonic()
        with self._lock:
            hits = self._hits[client]
            while hits and now - hits[0] > 3600:
                hits.popleft()
            if len(hits) >= self.per_hour:
                return False, int(3600 - (now - hits[0])) + 1
            hits.append(now)
            if len(self._hits) > 10000:  # bound memory under abuse
                self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v})
            return True, 0


class RunSlotBusy(Exception):
    pass


class RunSlot:
    def __init__(self, max_wait_seconds: float, usage: UsageBudget):
        self.max_wait_seconds, self.usage = max_wait_seconds, usage
        self._lock = threading.Lock()

    @contextmanager
    def hold(self):
        """Wait for the slot, then count the time it is held."""
        if not self._lock.acquire(timeout=self.max_wait_seconds):
            raise RunSlotBusy
        started = time.monotonic()
        try:
            yield
        finally:
            self._lock.release()
            self.usage.record(time.monotonic() - started)
