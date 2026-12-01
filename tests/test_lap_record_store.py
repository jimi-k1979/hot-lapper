import json
from pathlib import Path

import pytest

from hotlapper.adapters.lap_record_store import JsonLapRecordStore


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "share" / "hot-lapper" / "lap-records.json"


def test_the_first_save_creates_the_directory_and_writes_version_1(path: Path) -> None:
    JsonLapRecordStore(path).save({"short-park": 77_408})

    assert json.loads(path.read_text()) == {
        "version": 1,
        "records": {"short-park": 77_408},
    }


@pytest.mark.parametrize("records", [{"short-park": 77_408, "other-ring": 5}, {}])
def test_saved_records_load_again_replacing_the_old_ones(
    path: Path, records: dict[str, int]
) -> None:
    JsonLapRecordStore(path).save({"short-park": 90_000})
    JsonLapRecordStore(path).save(records)

    assert JsonLapRecordStore(path).load() == records
    assert list(path.parent.iterdir()) == [path]


def test_a_missing_file_means_no_records_and_no_warning(
    path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    assert JsonLapRecordStore(path).load() == {}
    assert caplog.records == []


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b'{"version": 1, "rec', id="cut short"),
        pytest.param(b"\xff\xfe", id="not text"),
        pytest.param(b"[" * 200_000, id="nested too deeply"),
        pytest.param(b"[]", id="not an object"),
        pytest.param(b'{"records": {}}', id="no version"),
        pytest.param(b'{"version": 2, "records": {}}', id="unknown version"),
        pytest.param(b'{"version": 1}', id="no records"),
        pytest.param(b'{"version": 1, "records": []}', id="records not an object"),
        pytest.param(b'{"version": 1, "records": {"a": "1"}}', id="string time"),
        pytest.param(b'{"version": 1, "records": {"a": 1.5}}', id="fractional time"),
        pytest.param(b'{"version": 1, "records": {"a": true}}', id="true as a time"),
        pytest.param(b'{"version": 1, "records": {"a": 0}}', id="unbeatable time"),
    ],
)
def test_a_corrupt_file_means_no_records_and_is_set_aside_with_a_warning(
    path: Path, caplog: pytest.LogCaptureFixture, content: bytes
) -> None:
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    store = JsonLapRecordStore(path)

    assert store.load() == {}
    bad = path.with_name("lap-records.json.bad")
    [warning] = caplog.records
    assert warning.levelname == "WARNING"
    assert str(bad) in warning.getMessage()

    store.save({"short-park": 77_408})
    assert bad.read_bytes() == content
    assert store.load() == {"short-park": 77_408}


def test_an_unreadable_file_is_left_alone_and_nothing_is_saved_that_session(
    path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    JsonLapRecordStore(path).save({"short-park": 77_408})
    path.chmod(0o000)
    store = JsonLapRecordStore(path)

    assert store.load() == {}
    [warning] = caplog.records
    assert warning.levelname == "WARNING"
    assert str(path) in warning.getMessage()
    assert "won't be saved" in warning.getMessage()

    store.save({"short-park": 90_000})
    path.chmod(0o600)
    assert list(path.parent.iterdir()) == [path]
    assert JsonLapRecordStore(path).load() == {"short-park": 77_408}


def test_a_failed_save_warns_and_carries_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    blocker = tmp_path / "hot-lapper"
    blocker.write_text("not a directory")
    path = blocker / "lap-records.json"

    JsonLapRecordStore(path).save({"short-park": 77_408})

    [warning] = caplog.records
    assert warning.levelname == "WARNING"
    assert str(path) in warning.getMessage()


def test_a_save_that_fails_at_the_last_moment_keeps_the_old_records(
    path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise OSError("the disk is full")

    store = JsonLapRecordStore(path)
    store.save({"short-park": 90_000})
    monkeypatch.setattr("os.replace", fail)
    store.save({"short-park": 77_408})

    assert "the disk is full" in caplog.text
    assert store.load() == {"short-park": 90_000}
    assert list(path.parent.iterdir()) == [path]
