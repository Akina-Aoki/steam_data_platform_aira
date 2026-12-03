"""Tests for the Dagster steps. No real pipeline and no Snowflake."""

import dagster as dg
import pytest

from steam_data_platform.orchestration import ops


class FakeLoadInfo:
    """A hand-written stand-in for the LoadInfo that dlt returns."""

    def __init__(self, fail=False):
        self.loads_ids = ["1794818498.852425"]
        self.fail = fail
        self.checked = False

    def raise_on_failed_jobs(self):
        self.checked = True
        if self.fail:
            raise RuntimeError("a load job failed")


def test_ingest_checks_the_load(monkeypatch):
    """A good load: the step finishes, and the failure check was called."""
    load_info = FakeLoadInfo()
    monkeypatch.setattr(ops, "run_steam_pipeline", lambda: load_info)

    ops.ingest_steam(dg.build_op_context())

    assert load_info.checked


def test_ingest_fails_when_the_load_failed(monkeypatch):
    """A failed load must make the step fail."""
    monkeypatch.setattr(ops, "run_steam_pipeline", lambda: FakeLoadInfo(fail=True))

    with pytest.raises(RuntimeError):
        ops.ingest_steam(dg.build_op_context())