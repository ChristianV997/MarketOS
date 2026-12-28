"""Tests for backend.patterns.worker — RateLimiter + worker_safe decorator."""
import time

import pytest

from backend.patterns.worker import RateLimiter, worker_safe


def _clock(monkeypatch):
    now = [10_000.0]
    monkeypatch.setattr("backend.patterns.worker.time.time", lambda: now[0])
    return now


def _tick(clock, fn, ticks):
    for _ in range(ticks):
        fn()
        clock[0] += 10


class TestRateLimiter:
    def test_ready_initially(self):
        rl = RateLimiter(interval_s=10)
        assert rl.ready() is True

    def test_not_ready_after_mark(self):
        rl = RateLimiter(interval_s=10)
        rl.mark()
        assert rl.ready() is False

    def test_ready_after_interval_elapses(self):
        rl = RateLimiter(interval_s=0.01)
        rl.mark()
        rl.last_run = time.time() - 0.02  # simulate the interval having elapsed
        assert rl.ready() is True

    def test_reset_via_last_run_attribute(self):
        """Tests reset rate limiters by writing .last_run directly."""
        rl = RateLimiter(interval_s=999)
        rl.mark()
        assert rl.ready() is False
        rl.last_run = 0.0
        assert rl.ready() is True

    def test_force_skip_via_last_run_attribute(self):
        rl = RateLimiter(interval_s=999)
        rl.last_run = time.time()
        assert rl.ready() is False


class TestWorkerSafe:
    def test_success_passthrough(self):
        @worker_safe()
        def fn():
            return {"status": "ok", "value": 42}

        assert fn() == {"status": "ok", "value": 42}

    def test_exception_converted_to_error_status(self):
        @worker_safe()
        def fn():
            raise ValueError("boom")

        result = fn()
        assert result["status"] == "error"
        assert "boom" in result["error"]

    def test_rate_limited_skip(self):
        rl = RateLimiter(interval_s=999)
        rl.mark()
        calls = []

        @worker_safe(rate_limiter=rl)
        def fn():
            calls.append(1)
            return {"status": "ok"}

        result = fn()
        assert result == {"status": "skipped", "reason": "rate_limited"}
        assert calls == []  # body never executed

    def test_rate_limiter_marks_on_success(self):
        rl = RateLimiter(interval_s=999)
        rl.last_run = 0.0

        @worker_safe(rate_limiter=rl)
        def fn():
            return {"status": "ok"}

        fn()
        assert rl.ready() is False  # marked after success

    def test_idle_worker_waits_for_its_interval(self, monkeypatch):
        """A run that found nothing to do is still a run."""
        clock = _clock(monkeypatch)
        runs = []

        @worker_safe(rate_limiter=RateLimiter(interval_s=900))
        def fn():
            runs.append(clock[0])
            return {"status": "skipped", "reason": "no_opportunities"}

        _tick(clock, fn, 91)
        assert runs == [10_000.0, 10_900.0]

    def test_worker_waiting_for_input_runs_again_next_tick(self, monkeypatch):
        clock = _clock(monkeypatch)
        runs = []

        @worker_safe(rate_limiter=RateLimiter(interval_s=900))
        def fn():
            runs.append(1)
            return {"status": "skipped", "reason": "waiting_for_input"}

        _tick(clock, fn, 3)
        assert len(runs) == 3

    def test_an_off_kill_switch_does_not_delay_the_pause_when_it_turns_on(self, monkeypatch):
        clock = _clock(monkeypatch)
        halted, pauses = [], []

        @worker_safe(rate_limiter=RateLimiter(interval_s=60))
        def fn():
            if not halted:
                return {"status": "skipped", "reason": "kill_switch_off"}
            pauses.append(1)
            return {"status": "ok"}

        _tick(clock, fn, 1)
        halted.append(1)
        _tick(clock, fn, 1)
        assert len(pauses) == 1

    def test_crashing_worker_backs_off_up_to_its_interval(self, monkeypatch):
        clock = _clock(monkeypatch)
        runs = []

        @worker_safe(rate_limiter=RateLimiter(interval_s=300))
        def fn():
            runs.append(clock[0] - 10_000.0)
            raise RuntimeError("fail")

        _tick(clock, fn, 110)
        assert runs == [0, 60, 180, 420, 720, 1020]

    def test_crash_never_waits_longer_than_the_interval(self, monkeypatch):
        clock = _clock(monkeypatch)
        runs = []

        @worker_safe(rate_limiter=RateLimiter(interval_s=20))
        def fn():
            runs.append(1)
            raise RuntimeError("fail")

        _tick(clock, fn, 5)
        assert len(runs) == 3

    def test_completed_run_resets_the_crash_backoff(self, monkeypatch):
        clock = _clock(monkeypatch)
        runs = []

        @worker_safe(rate_limiter=RateLimiter(interval_s=300))
        def fn():
            runs.append(clock[0] - 10_000.0)
            if len(runs) != 3:
                raise RuntimeError("fail")
            return {"status": "ok"}

        _tick(clock, fn, 55)
        assert runs == [0, 60, 180, 480, 540]

    def test_preserves_function_name(self):
        @worker_safe()
        def _run_something():
            return {"status": "ok"}

        assert _run_something.__name__ == "_run_something"

    def test_no_rate_limiter_always_runs(self):
        calls = []

        @worker_safe()
        def fn():
            calls.append(1)
            return {"status": "ok"}

        fn()
        fn()
        assert len(calls) == 2
