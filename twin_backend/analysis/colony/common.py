"""Shared helpers for Member 6 modules (Colony Health Index & Swarming Detection).

All outputs are EXPERIMENTAL rule-based indicators on SIMULATED data.
They are not validated bee-health standards and not machine-learning predictions.
"""
from datetime import datetime, timezone

# Canonical risk-factor codes (contract section 5.3 / guide section 5.3).
HIGH_TEMPERATURE = "HIGH_TEMPERATURE"
LOW_TEMPERATURE = "LOW_TEMPERATURE"
HIGH_HUMIDITY = "HIGH_HUMIDITY"
LOW_HUMIDITY = "LOW_HUMIDITY"
SUDDEN_WEIGHT_LOSS = "SUDDEN_WEIGHT_LOSS"
ABNORMAL_SOUND = "ABNORMAL_SOUND"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _walk(node, out):
    """Collect every finding-like dict from an arbitrary structure.

    Accepted shapes (so M4/M5 output format changes rarely break M6):
      - a finding:  {"status", "riskFactors": [...], "message", "observedValue", "threshold", "timestampUtc"}
      - a list of findings
      - {"findings": [...]}  or  {"temperature": finding, "humidity": finding, ...}
      - a sound payload (contract 5.2) with soundStatus == "ABNORMAL"
    """
    if node is None:
        return
    if isinstance(node, list):
        for item in node:
            _walk(item, out)
        return
    if not isinstance(node, dict):
        return
    if isinstance(node.get("riskFactors"), list):
        out.append(node)
    if node.get("soundStatus") == "ABNORMAL":
        out.append({
            "status": "WARNING",
            "riskFactors": [ABNORMAL_SOUND],
            "message": "Abnormal synthetic sound features detected.",
            "observedValue": node.get("dominantFrequencyHz"),
            "threshold": None,
            "timestampUtc": node.get("timestampUtc"),
        })
    for key, value in node.items():
        if key != "riskFactors" and isinstance(value, (dict, list)):
            _walk(value, out)


def collect_findings(*sources) -> list:
    out = []
    for s in sources:
        _walk(s, out)
    return out


def collect_risk_factors(*sources) -> list:
    """Unique risk-factor codes, in first-seen order."""
    seen, factors = set(), []
    for f in collect_findings(*sources):
        for code in f.get("riskFactors", []):
            if isinstance(code, str) and code not in seen:
                seen.add(code)
                factors.append(code)
    return factors


def latest_timestamp(*sources):
    stamps = [f.get("timestampUtc") for f in collect_findings(*sources) if f.get("timestampUtc")]
    stamps += [s.get("timestampUtc") for s in sources if isinstance(s, dict) and s.get("timestampUtc")]
    return max(stamps) if stamps else None
