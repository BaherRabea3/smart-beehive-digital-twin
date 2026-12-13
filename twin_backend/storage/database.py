
import sqlite3
from pathlib import Path
from contextlib import contextmanager


# Database file in the project root
DB_PATH = Path(__file__).resolve().parents[2] / "smart_beehive.db"


def init_db():
    """Initialize all database tables."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS telemetry_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                temperature_c REAL NOT NULL,
                humidity_pct REAL NOT NULL,
                weight_kg REAL NOT NULL,
                sequence INTEGER
            );

            CREATE TABLE IF NOT EXISTS sound_features (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                scenario TEXT,
                dominant_frequency_hz REAL,
                spectral_energy REAL,
                sound_level REAL,
                sound_status TEXT
            );

            CREATE TABLE IF NOT EXISTS health_assessments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                health_index REAL,
                colony_status TEXT,
                swarming_risk TEXT,
                summary TEXT
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                severity TEXT,
                alert_type TEXT,
                message TEXT,
                acknowledged INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS actuator_states (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                timestamp_utc TEXT NOT NULL,
                fan_state TEXT,
                led_state TEXT,
                command_id TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_telemetry_device_time
            ON telemetry_readings(device_id, timestamp_utc);

            CREATE INDEX IF NOT EXISTS idx_sound_device_time
            ON sound_features(device_id, timestamp_utc);

            CREATE INDEX IF NOT EXISTS idx_assessment_device_time
            ON health_assessments(device_id, timestamp_utc);

            CREATE INDEX IF NOT EXISTS idx_alerts_device_time
            ON alerts(device_id, timestamp_utc);

            CREATE INDEX IF NOT EXISTS idx_actuator_device_time
            ON actuator_states(device_id, timestamp_utc);
        """)


@contextmanager
def get_connection():
    """Provide a safe database connection."""

    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _insert(query, values):
    with get_connection() as conn:
        cursor = conn.execute(query, values)
        return cursor.lastrowid


def _read_records(query, params=()):
    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]


# =========================
# SAVE FUNCTIONS
# =========================

def save_telemetry(data):
    return _insert("""
        INSERT INTO telemetry_readings
        (device_id, timestamp_utc, temperature_c,
         humidity_pct, weight_kg, sequence)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        data["deviceId"],
        data["timestampUtc"],
        data["temperatureC"],
        data["humidityPct"],
        data["weightKg"],
        data.get("sequence")
    ))


def save_sound_features(data):
    return _insert("""
        INSERT INTO sound_features
        (device_id, timestamp_utc, scenario,
         dominant_frequency_hz, spectral_energy,
         sound_level, sound_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        data["deviceId"],
        data["timestampUtc"],
        data.get("scenario"),
        data.get("dominantFrequencyHz"),
        data.get("spectralEnergy"),
        data.get("soundLevel"),
        data.get("soundStatus")
    ))


def save_assessment(data):
    return _insert("""
        INSERT INTO health_assessments
        (device_id, timestamp_utc, health_index,
         colony_status, swarming_risk, summary)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        data["deviceId"],
        data["timestampUtc"],
        data.get("healthIndex"),
        data.get("colonyStatus"),
        data.get("swarmingRisk"),
        data.get("summary")
    ))


def save_alert(data):
    return _insert("""
        INSERT INTO alerts
        (device_id, timestamp_utc, severity,
         alert_type, message, acknowledged)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        data["deviceId"],
        data["timestampUtc"],
        data.get("severity"),
        data.get("alertType"),
        data.get("message"),
        int(data.get("acknowledged", False))
    ))


def save_actuator_state(data):
    return _insert("""
        INSERT INTO actuator_states
        (device_id, timestamp_utc, fan_state,
         led_state, command_id)
        VALUES (?, ?, ?, ?, ?)
    """, (
        data["deviceId"],
        data["timestampUtc"],
        data.get("fan"),
        data.get("led"),
        data.get("lastCommandId")
    ))


# =========================
# READ FUNCTIONS
# =========================

def _validate_limit(limit):
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        raise ValueError("limit must be a positive integer")


def get_telemetry_history(device_id="hive-01", limit=100):
    _validate_limit(limit)
    return _read_records("""
        SELECT * FROM telemetry_readings
        WHERE device_id = ?
        ORDER BY timestamp_utc DESC, id DESC
        LIMIT ?
    """, (device_id, limit))


def get_sound_history(device_id="hive-01", limit=100):
    _validate_limit(limit)
    return _read_records("""
        SELECT * FROM sound_features
        WHERE device_id = ?
        ORDER BY timestamp_utc DESC, id DESC
        LIMIT ?
    """, (device_id, limit))


def get_assessment_history(device_id="hive-01", limit=100):
    _validate_limit(limit)
    return _read_records("""
        SELECT * FROM health_assessments
        WHERE device_id = ?
        ORDER BY timestamp_utc DESC, id DESC
        LIMIT ?
    """, (device_id, limit))


def get_alert_history(device_id="hive-01", limit=100):
    _validate_limit(limit)
    return _read_records("""
        SELECT * FROM alerts
        WHERE device_id = ?
        ORDER BY timestamp_utc DESC, id DESC
        LIMIT ?
    """, (device_id, limit))


def get_actuator_history(device_id="hive-01", limit=100):
    _validate_limit(limit)
    return _read_records("""
        SELECT * FROM actuator_states
        WHERE device_id = ?
        ORDER BY timestamp_utc DESC, id DESC
        LIMIT ?
    """, (device_id, limit))
