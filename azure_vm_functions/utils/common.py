from datetime import timezone

UTC = timezone.utc

def stamp(dt):
    return dt.astimezone(UTC).isoformat() if dt else None


def num(value):
    return round(value, 4) if value is not None else None


def classify(gb, low):
    if gb is None:
        return "Unknown"
    if gb < low:
        return "Low"
    if gb < low * 10:
        return "Medium"
    return "High"
