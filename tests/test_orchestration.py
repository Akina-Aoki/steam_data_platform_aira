"""Tests for the Dagster steps. No real pipeline, no real dbt and no Snowflake."""

import dagster as dg
import pytest

from steam_data_platform.orchestration import definitions, ops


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


class FakeCompleted:
    """A hand-written stand-in for what subprocess.run returns."""

    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


@pytest.fixture
def patch_run(monkeypatch):
    """Return a function that makes subprocess.run answer with a fake result."""

    def _patch(result: FakeCompleted) -> list[list[str]]:
        calls: list[list[str]] = []

        def fake_run(command, **kwargs):
            calls.append(command)
            return result

        monkeypatch.setattr(ops.subprocess, "run", fake_run)
        return calls

    return _patch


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


def test_dbt_project_dir_has_profiles():
    """The folder the step points dbt to is the real dbt project."""
    assert (ops.DBT_PROJECT_DIR / "profiles.yml").is_file()


def test_dbt_build_runs_dbt_build(patch_run):
    """A good dbt run: the step calls dbt build with the project folder twice."""
    calls = patch_run(FakeCompleted(stdout="Done. PASS=1 WARN=0 ERROR=0"))

    ops.dbt_build(dg.build_op_context())

    folder = str(ops.DBT_PROJECT_DIR)
    assert calls == [
        ["dbt", "build", "--project-dir", folder, "--profiles-dir", folder]
    ]


def test_dbt_build_fails_when_dbt_fails(patch_run):
    """A non-zero exit code of dbt must make the step fail."""
    patch_run(FakeCompleted(returncode=1, stdout="1 of 1 ERROR"))

    with pytest.raises(dg.Failure):
        ops.dbt_build(dg.build_op_context())


def test_job_runs_dbt_after_a_good_load(monkeypatch, patch_run):
    """The whole job with fakes: a good load, then dbt build runs once."""
    monkeypatch.setattr(ops, "run_steam_pipeline", lambda: FakeLoadInfo())
    calls = patch_run(FakeCompleted())

    result = definitions.hourly_steam_job.execute_in_process()

    assert result.success
    assert len(calls) == 1


def test_job_skips_dbt_when_the_load_failed(monkeypatch, patch_run):
    """The whole job with fakes: a failed load, so dbt build must NOT run."""
    monkeypatch.setattr(ops, "run_steam_pipeline", lambda: FakeLoadInfo(fail=True))
    calls = patch_run(FakeCompleted())

    result = definitions.hourly_steam_job.execute_in_process(raise_on_error=False)

    assert not result.success
    assert calls == []


def test_ingest_job_loads_and_does_not_run_dbt(monkeypatch, patch_run):
    """The hourly job: a good load, and dbt build must NOT run."""
    monkeypatch.setattr(ops, "run_steam_pipeline", lambda: FakeLoadInfo())
    calls = patch_run(FakeCompleted())

    result = definitions.hourly_ingest_job.execute_in_process()

    assert result.success
    assert calls == []


def test_daily_dbt_job_runs_dbt_and_does_not_load(monkeypatch, patch_run):
    """The daily job: dbt build runs once, and nothing is loaded."""

    def no_load():
        raise AssertionError("the daily dbt job must not load data")

    monkeypatch.setattr(ops, "run_steam_pipeline", no_load)
    calls = patch_run(FakeCompleted())

    result = definitions.daily_dbt_job.execute_in_process()

    assert result.success
    assert len(calls) == 1


def test_schedules_point_to_the_right_jobs():
    """The hourly schedule loads, the daily schedule runs dbt."""
    assert definitions.hourly_steam_schedule.job_name == "hourly_ingest_job"
    assert definitions.daily_dbt_schedule.job_name == "daily_dbt_job"