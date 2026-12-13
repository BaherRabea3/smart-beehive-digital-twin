
import pytest

from twin_backend.storage import database


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_beehive.db"
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    return db_file


def test_database_tables_created(test_db):
    with database.get_connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    expected = {
        "telemetry_readings",
        "sound_features",
        "health_assessments",
        "alerts",
        "actuator_states",
    }

    assert expected.issubset(tables)


def test_save_and_read_telemetry(test_db):
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:00:00Z",
        "temperatureC": 34.5,
        "humidityPct": 62.0,
        "weightKg": 28.5,
        "sequence": 1,
    }

    record_id = database.save_telemetry(data)

    history = database.get_telemetry_history("hive-01")

    assert record_id > 0
    assert len(history) == 1
    assert history[0]["temperature_c"] == 34.5
    assert history[0]["humidity_pct"] == 62.0


def test_save_and_read_sound(test_db):
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:00:00Z",
        "scenario": "normal",
        "dominantFrequencyHz": 220.0,
        "spectralEnergy": 0.014,
        "soundLevel": 61.5,
        "soundStatus": "NORMAL",
    }

    database.save_sound_features(data)
    history = database.get_sound_history("hive-01")

    assert len(history) == 1
    assert history[0]["sound_status"] == "NORMAL"


def test_save_and_read_assessment(test_db):
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:00:00Z",
        "healthIndex": 95,
        "colonyStatus": "HEALTHY",
        "swarmingRisk": "LOW",
        "summary": "Colony condition is normal",
    }

    database.save_assessment(data)
    history = database.get_assessment_history("hive-01")

    assert len(history) == 1
    assert history[0]["health_index"] == 95


def test_save_and_read_alert(test_db):
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:00:00Z",
        "severity": "WARNING",
        "alertType": "HIGH_TEMPERATURE",
        "message": "Temperature is above threshold",
    }

    database.save_alert(data)
    history = database.get_alert_history("hive-01")

    assert len(history) == 1
    assert history[0]["acknowledged"] == 0


def test_save_and_read_actuator_state(test_db):
    data = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:00:00Z",
        "fan": "ON",
        "led": "OFF",
        "lastCommandId": "cmd-001",
    }

    database.save_actuator_state(data)
    history = database.get_actuator_history("hive-01")

    assert len(history) == 1
    assert history[0]["fan_state"] == "ON"
    assert history[0]["led_state"] == "OFF"


def test_history_is_append_only(test_db):
    first = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:00:00Z",
        "temperatureC": 34.0,
        "humidityPct": 60.0,
        "weightKg": 28.0,
    }

    second = {
        "deviceId": "hive-01",
        "timestampUtc": "2026-12-13T00:01:00Z",
        "temperatureC": 35.0,
        "humidityPct": 61.0,
        "weightKg": 28.2,
    }

    database.save_telemetry(first)
    database.save_telemetry(second)

    history = database.get_telemetry_history("hive-01")

    assert len(history) == 2
    assert history[0]["temperature_c"] == 35.0
    assert history[1]["temperature_c"] == 34.0


def test_invalid_limit(test_db):
    with pytest.raises(ValueError):
        database.get_telemetry_history(limit=0)
