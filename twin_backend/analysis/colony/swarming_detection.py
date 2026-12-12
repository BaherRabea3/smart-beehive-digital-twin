"""Experimental swarming-risk heuristic (NOT a validated predictor). Owner: Member 6."""
from .common import SUDDEN_WEIGHT_LOSS, ABNORMAL_SOUND, collect_risk_factors


def assess_swarming_risk(weight_findings, sound_findings) -> dict:
    """HIGH   = sudden weight loss AND abnormal (synthetic) acoustic features
    MEDIUM = exactly one of the two
    LOW    = neither
    """
    weight_loss = SUDDEN_WEIGHT_LOSS in collect_risk_factors(weight_findings)
    abnormal = ABNORMAL_SOUND in collect_risk_factors(sound_findings)

    factors = []
    if weight_loss:
        factors.append(SUDDEN_WEIGHT_LOSS)
    if abnormal:
        factors.append(ABNORMAL_SOUND)

    if weight_loss and abnormal:
        risk = "HIGH"
        explanation = ("Possible swarming (heuristic): sudden weight loss together with "
                       "abnormal synthetic acoustic features.")
    elif weight_loss or abnormal:
        risk = "MEDIUM"
        what = "sudden weight loss" if weight_loss else "abnormal synthetic acoustic features"
        explanation = f"Swarming risk MEDIUM (heuristic): only {what} detected."
    else:
        risk = "LOW"
        explanation = "No swarming indicators detected."

    return {"swarmingRisk": risk, "riskFactors": factors, "explanation": explanation}
