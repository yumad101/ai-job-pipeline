import pytest

import pipeline.runctx as runctx


@pytest.fixture(autouse=True)
def _isolate_run_file(tmp_path, monkeypatch):
    """Tests must not read a real work/run.json left over from a local run."""
    monkeypatch.setattr(runctx, "RUN_FILE", tmp_path / "run.json")
    monkeypatch.delenv("RUN_LOCATIONS", raising=False)
