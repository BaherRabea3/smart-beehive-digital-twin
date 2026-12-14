import pytest

from twin_backend.storage import database


@pytest.fixture(autouse=True)
def _isolated_database(tmp_path, monkeypatch):
    """Send every test's SQLite writes to a temporary file.

    Without this, tests that call MQTTClient.handle_message() would append
    rows to the real smart_beehive.db in the project root.
    """
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "isolated_test.db")