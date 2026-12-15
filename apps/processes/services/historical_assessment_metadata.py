"""Metadata shared by historical SOVA imports and profile rendering."""

ASSESSMENT_TYPES = {"personality", "motivation", "verbal", "logical", "numerical"}
SCALES = {"sten", "one_to_five", "percentile"}
METADATA_COLUMNS = {
    "full name", "first name", "last name", "email", "candidate id",
    "result id", "time added", "time completed", "language", "status",
    "labels", "ats id", "total time spent", "total time spent (s)", "sova score",
}


def is_metadata_column(name):
    return str(name or "").strip().casefold() in METADATA_COLUMNS


def detect_assessment_type(filename):
    name = str(filename or "").lower()
    for assessment_type in ("personality", "motivation", "verbal", "logical", "numerical"):
        if assessment_type in name:
            return assessment_type
    return "unknown"


def detect_scale(filename):
    name = str(filename or "").lower()
    if "sten" in name:
        return "sten"
    if any(label in name for label in ("1-to-5", "1_to_5", "1 to 5")):
        return "one_to_five"
    if "percentile" in name:
        return "percentile"
    return "unknown"


def resolve_historical_metadata(result):
    """Recover missing metadata from the recorded original filename when possible."""
    assessment_type = (result.assessment_type or "").strip().lower()
    scale = (result.scale or "").strip().lower()
    if scale in {"1-to-5", "1_to_5", "1 to 5", "one-to-five"}:
        scale = "one_to_five"
    import_file = getattr(result, "import_file", None)
    filename = getattr(import_file, "original_filename", "") or ""
    if assessment_type not in ASSESSMENT_TYPES:
        assessment_type = detect_assessment_type(filename)
    if scale not in SCALES:
        scale = detect_scale(filename)
    return assessment_type, scale


def historical_personality_score_groups(results):
    """Return original personality export scores without mapping them to traits."""
    groups = []
    for result in results:
        assessment_type, scale = resolve_historical_metadata(result)
        if assessment_type != "personality" or scale not in SCALES:
            continue
        scores = [
            {"name": score.name, "value": score.score}
            for score in result.scores.all()
            if score.name and not is_metadata_column(score.name) and score.score is not None
        ]
        if scores:
            groups.append({"scale": scale, "scores": scores})
    return groups
