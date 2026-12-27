import os
from datetime import datetime, timedelta, timezone

from backend.jobs.runner import JobRegistry


class IngestionScheduler:
    def __init__(self, registry: JobRegistry, cron: str | None = None, feature_flag: str | None = None):
        self.registry = registry
        self.cron = cron or os.getenv("INGESTION_CRON", "0 * * * *")
        self.feature_flag = os.getenv("FF_PILLAR_A_INGESTION", "false") if feature_flag is None else feature_flag
        self._last_slot: str | None = None
        self._last_tick: datetime | None = None

    @property
    def is_enabled(self) -> bool:
        return str(self.feature_flag).strip().lower() in {"1", "true", "yes", "on"}

    def _window_name(self) -> str:
        minute, hour, *_ = self.cron.split()
        if minute == "*":
            return "minute"
        if hour == "*":
            return "hour"
        return "day"

    def _slot(self, now: datetime) -> str:
        window = self._window_name()
        if window == "minute":
            return now.strftime("%Y%m%d%H%M")
        if window == "hour":
            return now.strftime("%Y%m%d%H")
        return now.strftime("%Y%m%d")

    def _matches(self, moment: datetime) -> bool:
        minute, hour, day, month, weekday = self.cron.split()
        checks = [
            (minute, moment.minute),
            (hour, moment.hour),
            (day, moment.day),
            (month, moment.month),
            (weekday, moment.isoweekday() % 7),  # cron counts from Sunday
        ]
        return all(expr == "*" or int(expr) == value for expr, value in checks)

    def _due(self, now: datetime) -> datetime | None:
        """The scheduled minute to run for: any minute since the previous tick, at most a day back.

        Ticks are minutes apart, so matching only the current minute would skip slots. The first
        tick looks at the current minute alone, so a restart replays nothing.
        """
        if not self.is_enabled:
            return None
        moment = now
        if self._last_tick is not None:
            moment = min(now, max(self._last_tick + timedelta(minutes=1), now - timedelta(days=1)))
        while True:
            if self._matches(moment) and self._slot(moment) != self._last_slot:
                return moment
            if moment >= now:
                return None
            moment = min(now, moment + timedelta(minutes=1))

    def should_run(self, now: datetime | None = None) -> bool:
        return self._due(now or datetime.now(timezone.utc)) is not None

    def trigger_now(self, now: datetime | None = None) -> list[dict]:
        now = now or datetime.now(timezone.utc)
        self._last_slot = self._slot(now)
        return self.registry.run_all(now=now, window=self._window_name())

    def tick(self, now: datetime | None = None) -> list[dict]:
        now = now or datetime.now(timezone.utc)
        due = self._due(now)
        self._last_tick = now
        if due is None:
            return []
        self._last_slot = self._slot(due)
        return self.registry.run_all(now=now, window=self._window_name())
