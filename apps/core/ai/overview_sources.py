"""Version-bound overview input metadata. Never persist full prompts or notes."""
import re
import json
from django.utils import timezone

FEATURES = {"personality_interpretation", "motivation_interpretation", "cognitive_interpretation"}

def capture_overview_sources(owner, feature, messages):
    if owner is None or feature not in FEATURES:
        return
    # Called only after sanitization. Only inspect the input section, not
    # administrator instructions or system messages.
    prompt = next((m.get("content") for m in messages if isinstance(m, dict)
                   and m.get("role") == "user" and isinstance(m.get("content"), str)), "")
    evidence = prompt.split("\nADMINISTRATOR AI GUIDANCE\n", 1)[0]
    groups = []
    def block(start, end):
        marker = "\n" + start + "\n"
        if marker not in evidence:
            return ""
        return evidence.split(marker, 1)[1].split("\n" + end + "\n", 1)[0].strip()
    from apps.reports.libraries.personality.content import TRAIT_PROFILE_CONTENT
    from .motivation_interpretation import MOTIVATION_DEFINITIONS, MOTIVATION_FACTOR_NAMES_SV, _motivation_definition_key
    from .shared_context import PURPOSE_LABELS, NO_CONTEXT_TEXT

    trait_labels = {}
    for key, entry in TRAIT_PROFILE_CONTENT.items():
        for name in (key, entry.get("label_sv"), entry.get("label_en")):
            if name:
                trait_labels[name.casefold()] = {"sv": entry["label_sv"], "en": entry["label_en"]}

    if feature == "personality_interpretation":
        traits = re.findall(r"^PERSONALITY TRAIT: (.+)$", evidence, re.M)
        if traits:
            rows = []
            for trait in traits:
                label = trait_labels.get(trait.split(" / ")[0].strip().casefold())
                if label and label not in rows:
                    rows.append(label)
            groups.append({"key": "personality_summary", "count": len(traits), "labels": rows})
        elif re.search(r"^- .+: STEN ", evidence, re.M):
            groups.append({"key": "personality_scores"})
        indicators = block("PERSONALITY INDICATOR INTERPRETATIONS BY THEME", "INTERVIEW EVIDENCE STATUS")
        try:
            indicator_data = json.loads(indicators)
        except (ValueError, TypeError):
            indicator_data = {}
        if isinstance(indicator_data, dict):
            count = sum(len(re.findall(r"^- ", value, re.M))
                        for value in indicator_data.values() if isinstance(value, str))
            if count:
                groups.append({"key": "personality_indicators", "count": count})
        notes = block("GENERAL INTERVIEW NOTES", "QUESTION-SPECIFIC INTERVIEW EVIDENCE")
        if notes and notes != "No general interview notes were provided.":
            groups.append({"key": "general_notes"})
        match = re.search(r"^Question-specific interview evidence: AVAILABLE \((\d+) saved answer/note record\(s\)\)", evidence, re.M)
        if match:
            groups.append({"key": "question_notes", "count": int(match.group(1))})
    if feature in ("personality_interpretation", "motivation_interpretation"):
        # Only persist recognized factor labels and the exact displayed input score.
        scores = re.findall(r"^- ([^\n:]+): STIVE ([0-5](?:\.\d+)?) of 5\s*$", evidence, re.M)
        if scores:
            rows = []
            for name, value in scores:
                key = _motivation_definition_key(name)
                if key in MOTIVATION_DEFINITIONS and 1 <= float(value) <= 5:
                    rows.append({"sv": MOTIVATION_FACTOR_NAMES_SV.get(key, key.replace("_", " ")),
                                 "en": key.replace("_", " ").capitalize(), "value": float(value)})
            groups.append({"key": "motivation", "count": len(scores), "rows": rows})
    if feature == "cognitive_interpretation":
        rows = []
        for label, score in re.findall(r"^- (Logical reasoning|Numerical reasoning|Verbal reasoning): percentile (\d{1,3})\s*$", evidence, re.M):
            if 0 <= int(score) <= 100:
                rows.append({"key": label.split()[0].lower(), "value": int(score)})
        if rows:
            groups.append({"key": "cognitive", "rows": rows})
    context = block("PROCESS CONTEXT", {
        "personality_interpretation": "PERSONALITY ASSESSMENT DATA",
        "motivation_interpretation": "MOTIVATION ASSESSMENT DATA",
        "cognitive_interpretation": "COGNITIVE ASSESSMENT DATA",
    }[feature])
    if context and context not in (NO_CONTEXT_TEXT, "No additional process context supplied.", "This is a historical profile. No original process context is available."):
        groups.append({"key": "context"})
    if "\nSELECTED PROCESS PURPOSE\n" in evidence:
        purpose = block("SELECTED PROCESS PURPOSE", "PROCESS CONTEXT")
        value = purpose.removeprefix("Purpose: ").strip()
        group = {"key": "purpose"}
        if value in PURPOSE_LABELS.values():
            group["detail"] = value
        groups.append(group)
    setattr(owner, "_overview_source_" + feature, {
        "version": 1, "captured_at": timezone.now().isoformat(),
        "groups": groups,
    })

def attach_overview_sources(owner, feature, result):
    # A fresh result without capture is explicitly untracked; never reuse an
    # older snapshot or trust a model-supplied metadata field.
    result.pop("_overview_sources", None)
    attr = "_overview_source_" + feature
    snapshot = getattr(owner, attr, None)
    if snapshot is not None:
        result["_overview_sources"] = snapshot
        delattr(owner, attr)
