"""Daily Colony Health report built from data stored in SQLite.

All values come from SIMULATED data. Health Index and Swarming Risk are
experimental rule-based indicators, not validated biological diagnoses.
Report days are UTC calendar days.
"""

from datetime import date, datetime, timedelta, timezone

from twin_backend.storage import database

_TELEMETRY_TABLE = "telemetry_readings"
_ASSESSMENT_TABLE = "health_assessments"
_ALERT_TABLE = "alerts"
_ACTUATOR_TABLE = "actuator_states"
_ALLOWED_TABLES = {
    _TELEMETRY_TABLE,
    _ASSESSMENT_TABLE,
    _ALERT_TABLE,
    _ACTUATOR_TABLE,
}
_SEVERITY_ORDER = {"CRITICAL": 0, "WARNING": 1}


def _day_bounds(report_date):
    """Return (day, start, end) for a UTC calendar day.

    start/end are ISO strings WITHOUT the trailing 'Z' so that a reading
    at exactly 00:00:00Z belongs to the new day, even with fractional seconds.
    """
    if isinstance(report_date, datetime):
        raise ValueError("report_date must be a date or a YYYY-MM-DD string")

    if isinstance(report_date, str):
        try:
            day = datetime.strptime(report_date, "%Y-%m-%d").date()
        except ValueError as error:
            raise ValueError("report_date must be in YYYY-MM-DD format") from error
    elif isinstance(report_date, date):
        day = report_date
    else:
        raise ValueError("report_date must be a date or a YYYY-MM-DD string")

    start = f"{day.isoformat()}T00:00:00"
    end = f"{(day + timedelta(days=1)).isoformat()}T00:00:00"
    return day, start, end


def _fetch_range(table, device_id, start, end):
    """Read rows of one device with start <= timestamp_utc < end, oldest first."""
    if table not in _ALLOWED_TABLES:
        raise ValueError(f"Unsupported table: {table}")

    query = f"""
        SELECT * FROM {table}
        WHERE device_id = ?
          AND timestamp_utc >= ?
          AND timestamp_utc < ?
        ORDER BY timestamp_utc ASC, id ASC
    """
    with database.get_connection() as conn:
        rows = conn.execute(query, (device_id, start, end)).fetchall()
    return [dict(row) for row in rows]


def _fetch_last_before(table, device_id, start):
    """Latest row of one device strictly before ``start``, or None."""
    if table not in _ALLOWED_TABLES:
        raise ValueError(f"Unsupported table: {table}")

    query = f"""
        SELECT * FROM {table}
        WHERE device_id = ?
          AND timestamp_utc < ?
        ORDER BY timestamp_utc DESC, id DESC
        LIMIT 1
    """
    with database.get_connection() as conn:
        row = conn.execute(query, (device_id, start)).fetchone()
    return dict(row) if row else None

def _min_avg_max(values):
    return {
        "min": round(min(values), 2),
        "avg": round(sum(values) / len(values), 2),
        "max": round(max(values), 2),
    }


def _summarize_telemetry(rows):
    if not rows:
        return {
            "readingCount": 0,
            "firstTimestampUtc": None,
            "lastTimestampUtc": None,
            "temperatureC": None,
            "humidityPct": None,
            "weightKg": None,
        }

    temps = [row["temperature_c"] for row in rows]
    hums = [row["humidity_pct"] for row in rows]
    weights = [row["weight_kg"] for row in rows]

    weight_stats = _min_avg_max(weights)
    weight_stats["start"] = round(weights[0], 3)
    weight_stats["end"] = round(weights[-1], 3)
    weight_stats["delta"] = round(weights[-1] - weights[0], 3)

    return {
        "readingCount": len(rows),
        "firstTimestampUtc": rows[0]["timestamp_utc"],
        "lastTimestampUtc": rows[-1]["timestamp_utc"],
        "temperatureC": _min_avg_max(temps),
        "humidityPct": _min_avg_max(hums),
        "weightKg": weight_stats,
    }


def get_telemetry_summary(report_date, device_id="hive-01"):
    """Min/avg/max temperature and humidity, plus weight start/end/delta."""
    _, start, end = _day_bounds(report_date)
    rows = _fetch_range(_TELEMETRY_TABLE, device_id, start, end)
    return _summarize_telemetry(rows)

def get_latest_assessment(report_date, device_id="hive-01"):
    """Latest stored colony assessment inside the day, or None if there is none."""
    _, start, end = _day_bounds(report_date)
    rows = _fetch_range(_ASSESSMENT_TABLE, device_id, start, end)
    if not rows:
        return None

    last = rows[-1]  # rows are ordered oldest -> newest
    return {
        "timestampUtc": last["timestamp_utc"],
        "healthIndex": last["health_index"],
        "colonyStatus": last["colony_status"],
        "swarmingRisk": last["swarming_risk"],
        "summary": last["summary"],
    }


def get_alerts_summary(report_date, device_id="hive-01"):
    """Alerts of the day grouped by (severity, alert type).

    Counts are STORED alert rows, not distinct incidents: the backend stores
    alerts on every analysis cycle, so one ongoing problem repeats.
    """
    _, start, end = _day_bounds(report_date)
    rows = _fetch_range(_ALERT_TABLE, device_id, start, end)

    groups = {}
    for row in rows:
        key = (row["severity"], row["alert_type"])
        ts = row["timestamp_utc"]
        group = groups.get(key)
        if group is None:
            groups[key] = {
                "severity": row["severity"],
                "alertType": row["alert_type"],
                "count": 1,
                "firstTimestampUtc": ts,
                "lastTimestampUtc": ts,
                "latestMessage": row["message"],
            }
        else:
            group["count"] += 1
            group["lastTimestampUtc"] = ts
            group["latestMessage"] = row["message"]

    by_type = sorted(
        groups.values(),
        key=lambda g: (_SEVERITY_ORDER.get(g["severity"], 99), str(g["alertType"])),
    )

    return {
        "totalCount": len(rows),
        "criticalCount": sum(1 for r in rows if r["severity"] == "CRITICAL"),
        "warningCount": sum(1 for r in rows if r["severity"] == "WARNING"),
        "byType": by_type,
    }

def get_actuator_events(report_date, device_id="hive-01"):
    """Fan/LED state CHANGES during the day (confirmed ESP32 states only).

    The first record of the day is compared with the last known state before
    the day. If there is no earlier state, the first record is reported as an
    event with previousFan/previousLed set to None.
    """
    _, start, end = _day_bounds(report_date)
    rows = _fetch_range(_ACTUATOR_TABLE, device_id, start, end)
    baseline = _fetch_last_before(_ACTUATOR_TABLE, device_id, start)

    previous = (baseline["fan_state"], baseline["led_state"]) if baseline else None
    events = []

    for row in rows:
        current = (row["fan_state"], row["led_state"])
        if current != previous:
            events.append({
                "timestampUtc": row["timestamp_utc"],
                "fan": row["fan_state"],
                "led": row["led_state"],
                "previousFan": previous[0] if previous else None,
                "previousLed": previous[1] if previous else None,
                "commandId": row["command_id"],
            })
        previous = current

    latest_state = None
    if rows:
        last = rows[-1]
        latest_state = {
            "timestampUtc": last["timestamp_utc"],
            "fan": last["fan_state"],
            "led": last["led_state"],
            "commandId": last["command_id"],
        }

    return {
        "recordCount": len(rows),
        "eventCount": len(events),
        "latestState": latest_state,
        "events": events,
    }

DISCLAIMERS = (
    "All values come from SIMULATED data (synthetic sound, simulated sensors).",
    "Health Index and Swarming Risk are experimental rule-based indicators, "
    "not validated biological diagnoses and not machine-learning predictions.",
    "Alert counts are stored alert records; the same ongoing condition can be "
    "stored repeatedly.",
)


def generate_daily_report(report_date, device_id="hive-01", generated_at=None):
    """Build the Daily Colony Health Summary for one UTC day from SQLite data.

    ``generated_at`` is optional (a timezone-aware datetime) so tests can be
    deterministic; by default the current UTC time is used.
    """
    day, _, _ = _day_bounds(report_date)

    moment = generated_at or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        raise ValueError("generated_at must be timezone-aware")
    generated_at_utc = moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    telemetry = get_telemetry_summary(day, device_id)
    assessment = get_latest_assessment(day, device_id)
    alerts = get_alerts_summary(day, device_id)
    actuators = get_actuator_events(day, device_id)

    notes = []
    if telemetry["readingCount"] == 0:
        notes.append("No telemetry readings were stored for this day.")
    if assessment is None:
        notes.append("No colony assessment was stored for this day.")
    if alerts["totalCount"] == 0:
        notes.append("No alerts were stored for this day.")
    if actuators["recordCount"] == 0:
        notes.append("No actuator state records were stored for this day.")

    has_data = (
        telemetry["readingCount"] > 0
        or assessment is not None
        or alerts["totalCount"] > 0
        or actuators["recordCount"] > 0
    )

    return {
        "reportDate": day.isoformat(),
        "deviceId": device_id,
        "timezone": "UTC",
        "generatedAtUtc": generated_at_utc,
        "hasData": has_data,
        "telemetry": telemetry,
        "latestAssessment": assessment,
        "alerts": alerts,
        "actuators": actuators,
        "notes": notes,
        "disclaimers": list(DISCLAIMERS),
    }

def _format_range(label, unit, stats):
    return (
        f"  {label}: min {stats['min']} / avg {stats['avg']} / "
        f"max {stats['max']} {unit}"
    )


def format_report_text(report):
    """Render a report dict from ``generate_daily_report`` as plain text."""
    lines = [
        "DAILY COLONY HEALTH SUMMARY",
        f"Hive: {report['deviceId']} | Date: {report['reportDate']} "
        f"({report['timezone']})",
        f"Generated at: {report['generatedAtUtc']}",
        "",
        "TELEMETRY",
    ]

    telemetry = report["telemetry"]
    if telemetry["readingCount"] == 0:
        lines.append("  No telemetry readings stored.")
    else:
        weight = telemetry["weightKg"]
        lines += [
            f"  Readings: {telemetry['readingCount']} "
            f"({telemetry['firstTimestampUtc']} to {telemetry['lastTimestampUtc']})",
            _format_range("Temperature", "C", telemetry["temperatureC"]),
            _format_range("Humidity", "%", telemetry["humidityPct"]),
            _format_range("Weight", "kg", weight),
            f"  Weight change: {weight['start']} -> {weight['end']} kg "
            f"({weight['delta']:+.3f} kg)",
        ]

    lines += ["", "LATEST COLONY ASSESSMENT (experimental)"]
    assessment = report["latestAssessment"]
    if assessment is None:
        lines.append("  No assessment stored.")
    else:
        lines += [
            f"  Time: {assessment['timestampUtc']}",
            f"  Health Index: {assessment['healthIndex']}",
            f"  Colony status: {assessment['colonyStatus']}",
            f"  Swarming risk: {assessment['swarmingRisk']}",
            f"  Summary: {assessment['summary']}",
        ]

    alerts = report["alerts"]
    lines += [
        "",
        "ALERTS",
        f"  Stored alerts: {alerts['totalCount']} "
        f"(critical {alerts['criticalCount']}, warning {alerts['warningCount']})",
    ]
    for group in alerts["byType"]:
        lines += [
            f"  [{group['severity']}] {group['alertType']} x{group['count']} "
            f"(first {group['firstTimestampUtc']}, last {group['lastTimestampUtc']})",
            f"      Latest message: {group['latestMessage']}",
        ]

    actuators = report["actuators"]
    lines += [
        "",
        "ACTUATOR EVENTS (confirmed by ESP32)",
        f"  State records: {actuators['recordCount']} | "
        f"State changes: {actuators['eventCount']}",
    ]
    for event in actuators["events"]:
        prev_fan = event["previousFan"] or "n/a"
        prev_led = event["previousLed"] or "n/a"
        lines.append(
            f"  {event['timestampUtc']}  fan {prev_fan} -> {event['fan']}, "
            f"led {prev_led} -> {event['led']} (command {event['commandId']})"
        )
    latest = actuators["latestState"]
    if latest is not None:
        lines.append(
            f"  Latest state: fan {latest['fan']}, led {latest['led']} "
            f"at {latest['timestampUtc']}"
        )

    if report["notes"]:
        lines += ["", "NOTES"]
        lines += [f"  - {note}" for note in report["notes"]]

    lines += ["", "DISCLAIMERS"]
    lines += [f"  - {text}" for text in report["disclaimers"]]

    return "\n".join(lines) + "\n"