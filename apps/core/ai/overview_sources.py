"""Version-bound overview input metadata. Never persist full prompts or notes."""
import re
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
    if feature == "personality_interpretation":
        traits = re.findall(r"^PERSONALITY TRAIT: (.+)$", evidence, re.M)
        if traits:
            groups.append({"key": "personality_summary", "count": len(traits)})
        elif re.search(r"^- .+: STEN ", evidence, re.M):
            groups.append({"key": "personality_scores"})
        indicators = block("PERSONALITY INDICATOR INTERPRETATIONS BY THEME", "INTERVIEW EVIDENCE STATUS")
        if indicators and indicators not in ("{}", "[]", "null"):
            groups.append({"key": "personality_indicators"})
        notes = block("GENERAL INTERVIEW NOTES", "QUESTION-SPECIFIC INTERVIEW EVIDENCE")
        if notes and notes != "No general interview notes were provided.":
            groups.append({"key": "general_notes"})
        match = re.search(r"^Question-specific interview evidence: AVAILABLE \((\d+) saved answer/note record\(s\)\)", evidence, re.M)
        if match:
            groups.append({"key": "question_notes", "count": int(match.group(1))})
    if feature in ("personality_interpretation", "motivation_interpretation"):
        # Fixed test scale; do not retain arbitrary factor labels or text.
        scores = re.findall(r"^- [^\n:]+: STIVE ([0-5](?:\.\d+)?) of 5\s*$", evidence, re.M)
        if scores:
            groups.append({"key": "motivation", "count": len(scores)})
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
    if context and context != "No additional process context supplied.":
        groups.append({"key": "context"})
    if "\nSELECTED PROCESS PURPOSE\n" in evidence:
        groups.append({"key": "purpose"})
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
