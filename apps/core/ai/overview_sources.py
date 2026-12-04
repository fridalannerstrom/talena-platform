"""Version-bound overview input metadata. Never persist full prompts or notes."""
import re
import json
from django.conf import settings
from django.utils import timezone

FEATURES = {"personality_interpretation", "motivation_interpretation", "cognitive_interpretation"}

def capture_overview_sources(owner, feature, messages):
    if owner is None:
        return
    if feature in ("personality_questions", "motivation_questions", "cognitive_questions"):
        capture_question_sources(owner, feature, messages)
        return
    if feature not in FEATURES:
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
    def excerpt(text, limit=280):
        text = " ".join(str(text or "").split())
        if len(text) <= limit:
            return text
        return text[:limit].rsplit(" ", 1)[0] + "…"

    def note_sections(text):
        sections = []
        heading = ""
        lines = []
        def flush():
            value = " ".join(lines).strip()
            if value:
                sections.append({"heading": heading, "text": excerpt(value, 220)})
        for line in text.splitlines():
            match = re.match(r"^\s*#{1,6}\s+(.+)$", line)
            if match:
                flush()
                heading = excerpt(match.group(1), 100)
                lines = []
            elif line.strip():
                lines.append(line.strip())
        flush()
        return sections[:4]

    # Free-text snapshots remain opt-in for production until retention and
    # access review is completed. Local development can exercise the UI.
    allow_free_text = getattr(settings, "AI_OVERVIEW_FREE_TEXT_EXCERPTS", settings.DEBUG)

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
            samples = []
            for match in re.finditer(r"^PERSONALITY TRAIT: ([^\n]+)\n(?:KANDIDATENS RESULTATSAMMANFATTNING|CANDIDATE-SPECIFIC RESULT SUMMARY):\n([\s\S]*?)(?=\n\n|\Z)", evidence, re.M):
                label = trait_labels.get(match.group(1).split(" / ")[0].strip().casefold())
                if label and match.group(2).strip():
                    samples.append({**label, "excerpt": excerpt(match.group(2), 220)})
            groups.append({"key": "personality_summary", "count": len(traits), "labels": rows, "samples": samples[:3]})
        # Record the exact trait scores sent in the sanitized assessment block,
        # including when candidate-specific trait summaries are also present.
        score_matches = re.findall(r"^- ([^\n:]+): STEN (\d+) of 10[ \t]*$", evidence, re.M)
        if score_matches:
            score_rows = []
            for name, value in score_matches:
                label = trait_labels.get(name.strip().casefold()) or {"sv": name.strip(), "en": name.strip()}
                score_rows.append({**label, "scale": "STEN", "value": int(value), "maximum": 10})
            groups.append({"key": "personality_scores", "count": len(score_rows), "rows": score_rows})
        indicators = block("PERSONALITY INDICATOR INTERPRETATIONS BY THEME", "INTERVIEW EVIDENCE STATUS")
        try:
            indicator_data = json.loads(indicators)
        except (ValueError, TypeError):
            indicator_data = {}
        if isinstance(indicator_data, dict):
            indicator_rows = []
            count = sum(len(re.findall(r"^- ", value, re.M))
                        for value in indicator_data.values() if isinstance(value, str))
            for value in indicator_data.values():
                if not isinstance(value, str):
                    continue
                for line in value.splitlines():
                    if not line.startswith("- "):
                        continue
                    parts = line[2:].split(": ", 2)
                    if len(parts) == 3 and parts[0].strip() and parts[1].strip():
                        indicator_rows.append({"trait": parts[0].strip(), "indicator": parts[1].strip()})
            if count:
                samples = [excerpt(line.removeprefix("- "), 200)
                           for value in indicator_data.values() if isinstance(value, str)
                           for line in value.splitlines() if line.startswith("- ")]
                groups.append({"key": "personality_indicators", "count": count,
                               "rows": indicator_rows, "excerpts": samples[:2]})
        notes = block("GENERAL INTERVIEW NOTES", "QUESTION-SPECIFIC INTERVIEW EVIDENCE")
        if notes and notes != "No general interview notes were provided.":
            groups.append({"key": "general_notes", **({"sections": note_sections(notes)} if allow_free_text else {})})
        match = re.search(r"^Question-specific interview evidence: AVAILABLE \((\d+) saved answer/note record\(s\)\)", evidence, re.M)
        if match:
            group = {"key": "question_notes", "count": int(match.group(1))}
            question_notes = block("QUESTION-SPECIFIC INTERVIEW EVIDENCE", "INTERVIEW EVIDENCE BOUNDARIES")
            if allow_free_text and question_notes and "\nTALENA SHARED PERSONALITY AI INPUT" not in question_notes:
                try:
                    records = json.loads(question_notes)
                except (ValueError, TypeError):
                    records = []
                if isinstance(records, list):
                    group["records"] = [
                        {"source": record.get("source") if record.get("source") in ("personality", "motivation", "cognitive") else "",
                         "question": excerpt(record.get("question"), 240),
                         "answer": excerpt(record.get("saved_answer_or_note"), 220)}
                        for record in records[:2] if isinstance(record, dict)
                        and isinstance(record.get("question"), str)
                        and isinstance(record.get("saved_answer_or_note"), str)
                    ]
            groups.append(group)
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
        for label, score, interpretation in re.findall(r"^- (Logical reasoning|Numerical reasoning|Verbal reasoning): percentile (\d{1,3})(?:\. ([^\n]+))?[ \t]*$", evidence, re.M):
            if 0 <= int(score) <= 100:
                rows.append({"key": label.split()[0].lower(), "value": int(score), "has_interpretation": bool(interpretation.strip())})
        if rows:
            groups.append({"key": "cognitive", "rows": rows, "has_interpretations": all(row["has_interpretation"] for row in rows), "has_percentile_guide": "\nPERCENTILE GUIDE (general, approximate interpretation context)\n" in evidence})
    context = block("PROCESS CONTEXT", {
        "personality_interpretation": "PERSONALITY ASSESSMENT DATA",
        "motivation_interpretation": "MOTIVATION ASSESSMENT DATA",
        "cognitive_interpretation": "COGNITIVE ASSESSMENT DATA",
    }[feature])
    if context and context not in (NO_CONTEXT_TEXT, "No additional process context supplied.", "This is a historical profile. No original process context is available."):
        groups.append({"key": "context", **({"excerpt": excerpt(context)} if allow_free_text else {})})
    if "\nSELECTED PROCESS PURPOSE\n" in evidence:
        purpose = block("SELECTED PROCESS PURPOSE", "PROCESS CONTEXT")
        value = purpose.removeprefix("Purpose: ").strip()
        group = {"key": "purpose"}
        if value in PURPOSE_LABELS.values():
            group["detail"] = value
            group["detail_sv"] = {"Recruitment": "Rekrytering", "Team Development": "Teamutveckling", "Leadership Development": "Ledarutveckling", "Flexible Process": "Flexibel process"}.get(value, value)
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


def capture_question_sources(owner, feature, messages):
    """Keep only recognized input metadata from the sanitized provider request."""
    from .shared_context import PURPOSE_LABELS, NO_CONTEXT_TEXT
    from apps.reports.libraries.personality.content import TRAIT_PROFILE_CONTENT
    attr = "_question_source_" + feature
    setattr(owner, attr, None)
    prompt = next((m.get("content") for m in messages if isinstance(m, dict)
                   and m.get("role") == "user" and isinstance(m.get("content"), str)), "")
    evidence = prompt.split("\nADMINISTRATOR AI GUIDANCE\n", 1)[0].split("\nPERSONALITY TRAIT SELECTION GUIDANCE\n", 1)[0]
    def block(start, end):
        marker = "\n" + start + "\n"
        if marker not in evidence:
            return ""
        return evidence.split(marker, 1)[1].split("\n" + end + "\n", 1)[0].strip()
    area = feature.removesuffix("_questions")
    heading = {"personality": "PERSONALITY ASSESSMENT DATA",
               "motivation": "MOTIVATION ASSESSMENT DATA",
               "cognitive": "COGNITIVE ASSESSMENT DATA"}[area]
    if "\n" + heading + "\n" not in evidence:
        return
    groups = []
    assessment = evidence.split("\n" + heading + "\n", 1)[1]
    if area == "personality":
        assessment = assessment.split("\nAVAILABLE TECHNICAL TRAIT NAMES\n", 1)[0].split("\nSELECTED TRAITS\n", 1)[0]
        scores = re.findall(r"^- ([^\n:]+): STEN (\d+) of 10[ \t]*$", assessment, re.M)
        if scores:
            groups.append({"key": "personality_scores", "count": len(scores)})
        selected = block("EXPLICIT USER-SELECTED TRAITS", "PERSONALITY TRAIT SELECTION GUIDANCE") or block("SELECTED TRAITS", "ADMINISTRATOR AI GUIDANCE")
        lookup = {}
        for key, entry in TRAIT_PROFILE_CONTENT.items():
            for name in (key, entry.get("label_sv"), entry.get("label_en")):
                if name:
                    lookup[name.casefold()] = entry
        labels = []
        for line in selected.splitlines():
            entry = lookup.get(line.removeprefix("- ").strip().casefold())
            if entry:
                labels.append({"sv": entry["label_sv"], "en": entry["label_en"]})
        if labels:
            groups.append({"key": "selected_traits", "labels": labels, "count": len(labels)})
    elif area == "motivation":
        scores = re.findall(r"^- [^\n:]+: STIVE ([0-5](?:\.\d+)?) of 5[ \t]*$", assessment, re.M)
        if scores:
            groups.append({"key": "motivation", "count": len(scores),
                           "question_input": True, "has_definitions": bool(re.search(r"^  Meaning: .+", assessment, re.M))})
    else:
        rows = [{"key": label.split()[0].lower(), "value": int(score)}
                for label, score in re.findall(r"^- (Logical reasoning|Numerical reasoning|Verbal reasoning): percentile (\d{1,3})[ \t]*$", assessment, re.M)
                if 0 <= int(score) <= 100]
        if rows:
            groups.append({"key": "cognitive", "rows": rows})
    if not groups:
        return
    context = block("PROCESS CONTEXT", heading)
    if context and context not in (NO_CONTEXT_TEXT, "No additional process context supplied.", "This is a historical profile. No original process context is available."):
        groups.append({"key": "context"})
    purpose = block("SELECTED PROCESS PURPOSE", "PROCESS CONTEXT").removeprefix("Purpose: ").strip()
    if purpose in PURPOSE_LABELS.values():
        groups.append({"key": "purpose", "detail": purpose,
                       "detail_sv": {"Recruitment": "Rekrytering", "Team Development": "Teamutveckling", "Leadership Development": "Ledarutveckling", "Flexible Process": "Flexibel process"}.get(purpose, purpose)})
    setattr(owner, attr, {"version": 1, "captured_at": timezone.now().isoformat(), "groups": groups})


def attach_question_sources(owner, feature, result):
    attr = "_question_source_" + feature
    snapshot = getattr(owner, attr, None)
    setattr(owner, attr, None)
    result.pop("_question_sources", None)
    if snapshot:
        result["_question_sources"] = [snapshot for _ in result.get("questions", [])]


def normalise_question_basis(value):
    """Optional model-authored evidence summary, not verified provenance."""
    if not isinstance(value, list):
        return []
    return [" ".join(item.split())[:240] for item in value[:4]
            if isinstance(item, str) and item.strip()]
