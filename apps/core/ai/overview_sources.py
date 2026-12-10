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
        prioritized_traits_text = block(
            "PROJECT-PRIORITIZED PERSONALITY TRAITS",
            "PROJECT PRIORITY INTERPRETATION BOUNDARY",
        )
        prioritized_trait_rows = []
        for line in prioritized_traits_text.splitlines():
            match = re.match(r"^- ([^:\\n]+?)(?:: (.*))?$", line.strip())
            if not match:
                continue
            trait_name, reason = match.groups()
            label = trait_labels.get(trait_name.strip().casefold())
            if not label:
                label = {"sv": trait_name.strip(), "en": trait_name.strip()}
            prioritized_trait_rows.append({
                "sv": label["sv"], "en": label["en"],
                "reason": excerpt(reason, 240) if reason else "",
            })
        if prioritized_trait_rows:
            groups.append({
                "key": "selected_traits",
                "count": len(prioritized_trait_rows),
                "rows": prioritized_trait_rows,
            })

        trait_blocks = list(re.finditer(
            r"^(?:PERSONALITY TRAIT|TRAIT): ([^\n]+)([\s\S]*?)(?=^(?:PERSONALITY TRAIT|TRAIT): |\Z)",
            evidence, re.M,
        ))
        if trait_blocks:
            rows = []
            samples = []
            for match in trait_blocks:
                trait_name, body = match.groups()
                label = trait_labels.get(trait_name.split(" / ")[0].strip().casefold())
                if label and label not in rows:
                    rows.append(label)
                summary_match = re.search(
                    r"^(?:KANDIDATENS RESULTATSAMMANFATTNING|CANDIDATE-SPECIFIC RESULT SUMMARY):[ \t]*(.*)$",
                    body, re.M,
                )
                if summary_match:
                    summary = summary_match.group(1).strip()
                    if not summary:
                        summary = next(
                            (line.strip() for line in body[summary_match.end():].splitlines() if line.strip()),
                            "",
                        )
                    if summary:
                        # Keep the saved description even when a trait's
                        # localized display name is not in the current label map.
                        sample_label = label
                        if not sample_label:
                            parts = [part.strip() for part in trait_name.split(" / ", 1)]
                            sample_label = {
                                "en": parts[0] if parts else trait_name.strip(),
                                "sv": parts[1] if len(parts) > 1 else (parts[0] if parts else trait_name.strip()),
                            }
                        samples.append({**sample_label, "excerpt": excerpt(summary, 1200)})
            groups.append({"key": "personality_summary", "count": len(trait_blocks), "labels": rows, "samples": samples})
        score_rows = []
        for match in trait_blocks:
            trait_name, body = match.groups()
            score_match = re.search(r"^CANDIDATE RESULT: STEN (\d{1,2}) of 10[ \t]*$", body, re.M)
            label = trait_labels.get(trait_name.split(" / ")[0].strip().casefold())
            if label and score_match and 1 <= int(score_match.group(1)) <= 10:
                score_rows.append({**label, "scale": "STEN", "value": int(score_match.group(1))})
        # Keep support for older prompt snapshots that stored score rows as bullets.
        for name, value in re.findall(r"^- ([^\n:]+): STEN (\d{1,2}) of 10[ \t]*$", evidence, re.M):
            label = trait_labels.get(name.split(" / ")[0].strip().casefold())
            row = {**label, "scale": "STEN", "value": int(value)} if label and 1 <= int(value) <= 10 else None
            if row and row not in score_rows:
                score_rows.append(row)
        if score_rows:
            groups.append({"key": "personality_scores", "count": len(score_rows), "rows": score_rows})
        indicators = block("PERSONALITY INDICATOR INTERPRETATIONS BY THEME", "INTERVIEW EVIDENCE STATUS")
        try:
            indicator_data = json.loads(indicators)
        except (ValueError, TypeError):
            indicator_data = {}
        if isinstance(indicator_data, dict):
            rows = []
            for value in indicator_data.values():
                if not isinstance(value, str):
                    continue
                for line in value.splitlines():
                    match = re.match(r"^- ([^:\n]+): ([^:\n]+): (.+)$", line)
                    if not match:
                        continue
                    trait_name, indicator_name, text = match.groups()
                    trait = trait_labels.get(trait_name.strip().casefold())
                    if trait and indicator_name.strip() and text.strip():
                        rows.append({
                            "trait_sv": trait["sv"], "trait_en": trait["en"],
                            "indicator": excerpt(indicator_name, 120),
                            "interpretation": excerpt(text, 300),
                        })
            if rows:
                groups.append({"key": "personality_indicators", "count": len(rows), "rows": rows})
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
        # Store only recognized factor names and values from the sanitized AI input.
        motivation_data = block("MOTIVATION ASSESSMENT DATA", "MOTIVATION DATA AVAILABILITY")
        matches = list(re.finditer(
            r"^- ([^\n:]+): STIVE ([0-5](?:\.\\d+)?) of 5"
            r"(?:\n  Meaning: ([^\n]*))?"
            r"(?:\n  Score meaning: ([^\n]*))?",
            motivation_data, re.M,
        ))
        rows = []
        for rank, match in enumerate(matches, start=1):
            name, value, definition, score_meaning = match.groups()
            key = _motivation_definition_key(name)
            if key not in MOTIVATION_DEFINITIONS or not 1 <= float(value) <= 5:
                continue
            row = {
                "sv": MOTIVATION_FACTOR_NAMES_SV.get(key, key.replace("_", " ")),
                "en": key.replace("_", " ").capitalize(),
                "scale": "STIVE", "value": float(value), "rank": rank,
            }
            if definition:
                row["definition"] = excerpt(definition, 300)
            if score_meaning:
                row["score_meaning"] = excerpt(score_meaning, 160)
            rows.append(row)
        if rows:
            groups.append({"key": "motivation", "count": len(rows), "rows": rows})
    if feature == "cognitive_interpretation":
        rows = []
        labels_sv = {
            "Logical reasoning": "Logisk förmåga",
            "Numerical reasoning": "Numerisk förmåga",
            "Verbal reasoning": "Verbal förmåga",
            "Logisk förmåga": "Logisk förmåga",
            "Numerisk förmåga": "Numerisk förmåga",
            "Verbal förmåga": "Verbal förmåga",
            "Logiskt resonemang": "Logiskt resonemang",
            "Numeriskt resonemang": "Numeriskt resonemang",
            "Verbalt resonemang": "Verbalt resonemang",
        }
        labels_en = {
            "Logical reasoning": "Logical reasoning",
            "Numerical reasoning": "Numerical reasoning",
            "Verbal reasoning": "Verbal reasoning",
            "Logisk förmåga": "Logical reasoning",
            "Numerisk förmåga": "Numerical reasoning",
            "Verbal förmåga": "Verbal reasoning",
            "Logiskt resonemang": "Logical reasoning",
            "Numeriskt resonemang": "Numerical reasoning",
            "Verbalt resonemang": "Verbal reasoning",
        }
        key_by_label = {
            "Logical reasoning": "logical",
            "Numerical reasoning": "numerical",
            "Verbal reasoning": "verbal",
            "Logisk förmåga": "logical",
            "Numerisk förmåga": "numerical",
            "Verbal förmåga": "verbal",
            "Logiskt resonemang": "logical",
            "Numeriskt resonemang": "numerical",
            "Verbalt resonemang": "verbal",
        }
        labels_pattern = "|".join(re.escape(label) for label in key_by_label)
        pattern = rf"^- ({labels_pattern}): (?:percentile|percentil) (\d{{1,3}})(?:\. ([^\n]+))?[ \t]*$"
        for label, score, interpretation in re.findall(pattern, evidence, re.M):
            if 0 <= int(score) <= 100:
                key = key_by_label[label]
                rows.append({
                    "key": key, "label_en": labels_en[label],
                    "label_sv": labels_sv[label], "scale": "percentile",
                    "value": int(score),
                    "has_interpretation": bool(interpretation.strip()),
                    **({"interpretation": excerpt(interpretation, 300)} if interpretation.strip() else {}),
                })
        has_percentile_guide = (
            "\nPERCENTILE GUIDE (general, approximate interpretation context)\n" in evidence
            or "\nPERCENTILGUIDE (generell, ungefärlig tolkningskontext)\n" in evidence
        )
        if rows:
            groups.append({
                "key": "cognitive", "rows": rows,
                "has_interpretations": all(row["has_interpretation"] for row in rows),
                "has_percentile_guide": has_percentile_guide,
            })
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
        "version": 1, "details_version": 1, "captured_at": timezone.now().isoformat(),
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
    from .motivation_interpretation import (
        MOTIVATION_DEFINITIONS, MOTIVATION_FACTOR_NAMES_SV, _motivation_definition_key,
    )
    from apps.reports.libraries.personality.content import TRAIT_PROFILE_CONTENT
    allow_free_text = getattr(settings, "AI_OVERVIEW_FREE_TEXT_EXCERPTS", settings.DEBUG)
    def excerpt(text, limit=280):
        text = " ".join(str(text or "").split())
        if len(text) <= limit:
            return text
        return text[:limit].rsplit(" ", 1)[0] + "…"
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
        score_rows = []
        for name, value in scores:
            entry = lookup.get(name.split(" / ")[0].strip().casefold())
            if entry and 1 <= int(value) <= 10:
                score_rows.append({"sv": entry["label_sv"], "en": entry["label_en"],
                                   "scale": "STEN", "value": int(value)})
        if score_rows:
            groups.append({"key": "personality_scores", "count": len(score_rows), "rows": score_rows})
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
        matches = list(re.finditer(
            r"^- ([^\n:]+): STIVE ([0-5](?:\.\d+)?) of 5"
            r"(?:\n  Meaning: ([^\n]*))?"
            r"(?:\n  Score meaning: ([^\n]*))?",
            assessment, re.M,
        ))
        rows = []
        for rank, match in enumerate(matches, start=1):
            name, value, definition, score_meaning = match.groups()
            key = _motivation_definition_key(name)
            if key not in MOTIVATION_DEFINITIONS or not 1 <= float(value) <= 5:
                continue
            row = {"sv": MOTIVATION_FACTOR_NAMES_SV.get(key, key.replace("_", " ")),
                   "en": key.replace("_", " ").capitalize(), "scale": "STIVE",
                   "value": float(value), "rank": rank}
            if definition:
                row["definition"] = " ".join(definition.split())[:300]
            if score_meaning:
                row["score_meaning"] = " ".join(score_meaning.split())[:160]
            rows.append(row)
        if rows:
            groups.append({"key": "motivation", "count": len(rows),
                           "question_input": True, "rows": rows,
                           "has_definitions": any(row.get("definition") for row in rows)})
    else:
        labels_sv = {"Logical reasoning": "Logiskt resonemang",
                     "Numerical reasoning": "Numeriskt resonemang",
                     "Verbal reasoning": "Verbalt resonemang"}
        rows = [{"key": label.split()[0].lower(), "label_en": label,
                 "label_sv": labels_sv[label], "scale": "percentile", "value": int(score)}
                for label, score in re.findall(r"^- (Logical reasoning|Numerical reasoning|Verbal reasoning): percentile (\d{1,3})[ \t]*$", assessment, re.M)
                if 0 <= int(score) <= 100]
        if rows:
            groups.append({"key": "cognitive", "rows": rows})
    if not groups:
        return
    context = block("PROCESS CONTEXT", heading)
    if context and context not in (NO_CONTEXT_TEXT, "No additional process context supplied.", "This is a historical profile. No original process context is available."):
        group = {"key": "context"}
        if allow_free_text:
            group["excerpt"] = excerpt(context)
        groups.append(group)
    purpose = block("SELECTED PROCESS PURPOSE", "PROCESS CONTEXT").removeprefix("Purpose: ").strip()
    if purpose in PURPOSE_LABELS.values():
        groups.append({"key": "purpose", "detail": purpose,
                       "detail_sv": {"Recruitment": "Rekrytering", "Team Development": "Teamutveckling", "Leadership Development": "Ledarutveckling", "Flexible Process": "Flexibel process"}.get(purpose, purpose)})
    setattr(owner, attr, {"version": 1, "details_version": 1, "captured_at": timezone.now().isoformat(), "groups": groups})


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
