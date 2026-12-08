from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

ALGORITHM = "exponential-v1"
FORECAST_HORIZONS = (7, 30, 90)
RISKS = ("low", "moderate", "high", "critical", "unknown")
QUALITY = ("insufficient", "limited", "stronger")


def as_utc(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Use a timezone-aware timestamp.")
    return value.astimezone(UTC)


def elapsed_days(baseline, evaluated_at):
    delta = as_utc(evaluated_at) - as_utc(baseline)
    if delta < timedelta(0):
        raise ValueError("The baseline cannot be later than the calculation.")
    seconds = Decimal(delta.days * 86400 + delta.seconds)
    return (seconds + Decimal(delta.microseconds).scaleb(-6)) / 86400


def estimate(days, half_life):
    try:
        days, half_life = Decimal(str(days)), Decimal(str(half_life))
    except InvalidOperation as error:
        raise ValueError("Use numeric elapsed days and half-life.") from error
    if not days.is_finite() or days < 0:
        raise ValueError("Elapsed days must be finite and non-negative.")
    if not half_life.is_finite() or not 1 <= half_life <= 3650:
        raise ValueError("Half-life must be between 1 and 3650 days.")
    with localcontext() as context:
        context.prec = 34
        result = Decimal(100) * (Decimal(2) ** (-days / half_life))
        return result.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validate_thresholds(low, moderate, high):
    if not all(type(value) is int for value in (low, moderate, high)):
        raise ValueError("Risk thresholds must be whole numbers.")
    if not 0 < high < moderate < low < 100:
        raise ValueError("Set risk thresholds so 0 < high < moderate < low < 100.")


def classify(index, low, moderate, high):
    validate_thresholds(low, moderate, high)
    if index is None:
        return "unknown"
    if index >= low:
        return "low"
    if index >= moderate:
        return "moderate"
    return "high" if index >= high else "critical"


def crossing_day(threshold, half_life):
    """Find the first whole elapsed day whose rounded index is below the threshold."""
    start, end = 0, half_life * 8
    while start < end:
        middle = (start + end) // 2
        if estimate(middle, half_life) < threshold:
            end = middle
        else:
            start = middle + 1
    return start


def forecast(baseline, evaluated_at, parameters):
    baseline, evaluated_at = as_utc(baseline), as_utc(evaluated_at)
    days = elapsed_days(baseline, evaluated_at)
    half_life = parameters["half_life_days"]
    return {
        "points": [
            {
                "days": offset,
                "at": (evaluated_at + timedelta(days=offset)).isoformat(),
                "index": float(estimate(days + offset, half_life)),
            }
            for offset in FORECAST_HORIZONS
        ],
        "crossings": [
            {
                "threshold": threshold,
                "date": (baseline + timedelta(days=crossing_day(threshold, half_life)))
                .date()
                .isoformat(),
                "already_below": estimate(days, half_life) < threshold,
            }
            for threshold in (
                parameters["low_threshold"],
                parameters["moderate_threshold"],
                parameters["high_threshold"],
            )
        ],
    }
