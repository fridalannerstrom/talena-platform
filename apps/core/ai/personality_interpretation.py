from __future__ import annotations

from .candidate_name_privacy import redact_candidate_name

import json
import math
from typing import Any, Iterable

from django.utils import timezone

from .openai_client import (
    get_openai_client,
    get_chat_model,
)

from .prompt_templates import (
    get_ai_prompt_instructions,
    get_ai_feature_prompt_instructions,
)

from .shared_context import (
    build_shared_ai_context,
    get_process_purpose_key,
)

from .personality_ai_evidence import (
    build_personality_ai_evidence_text,
)
from .motivation_interpretation import (
    MOTIVATION_DEFINITIONS,
    build_motivation_evidence_text,
    extract_motivation_results,
)
from apps.reports.libraries.personality.builder import (
    build_profile_from_resolved_report,
)
from apps.reports.libraries.personality.resolver import build_personality_reports_for_candidate

from .personality_motivation_interaction_policy import (
    PERSONALITY_MOTIVATION_INTERACTION_DEFAULT_EN,
    PERSONALITY_MOTIVATION_INTERACTION_DEFAULT_SV,
)
from .language import (
    get_ai_language_instruction,
    get_ai_system_language_instruction,
    normalize_ai_language,
    set_ai_content_language,
)


def _personality_interpretation_examples(
    language_code: str,
) -> dict[str, Any]:
    if normalize_ai_language(language_code) == "sv":
        return {
            "title": "Personlighetstolkning",
            "label": "AI-stödd tolkning",
            "first": "Första delen av tolkningen. ",
            "next": "Nästa del av tolkningen. ",
            "dynamics": (
                "En praktisk förklaring av hur viktiga "
                "personlighetspreferenser kan samverka."
            ),
            "motivation_interaction": (
                "En kort förklaring av hur personlighetspreferenser "
                "kan samspela med kandidatens motivationsfaktorer."
            ),
            "support": [
                "Första potentiellt stödjande mönstret",
                "Andra potentiellt stödjande mönstret",
                "Tredje potentiellt stödjande mönstret",
            ],
            "explore": [
                "Första området att utforska",
                "Andra området att utforska",
                "Tredje området att utforska",
            ],
            "context": (
                "Kort förklaring av underlaget, kontexten "
                "och tolkningens begränsningar."
            ),
        }

    return {
        "title": "Personality interpretation",
        "label": "AI-supported interpretation",
        "first": "First part of the interpretation. ",
        "next": "Next part of the interpretation. ",
        "dynamics": (
            "A practical explanation of how important personality "
            "preferences may work together."
        ),
        "motivation_interaction": (
            "A concise explanation of how personality preferences may "
            "interact with the candidate's motivation factors."
        ),
        "support": [
            "Pattern one",
            "Pattern two",
            "Pattern three",
        ],
        "explore": [
            "Area one",
            "Area two",
            "Area three",
        ],
        "context": (
            "Brief explanation of the evidence, context and limitations."
        ),
    }


def _normalise_motivation_score(value: Any) -> int | float | None:
    if value is None:
        return None

    try:
        score = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(score):
        return None

    score = max(1.0, min(5.0, score))

    return int(score) if score.is_integer() else score


def build_motivation_results_for_personality_owner(
    owner,
) -> list[dict[str, Any]]:
    """
    Build motivation evidence for the personality interaction insight.

    Active candidates use the existing Sova extraction helper. Historical
    candidates use their normalized imported profile so the feature behaves
    consistently in both candidate views.
    """

    process = owner.process

    if not getattr(process, "is_historical", False):
        return extract_motivation_results(owner)

    # Keep the processes service import lazy so the core AI module does not
    # introduce a startup import cycle through process views/models.
    from apps.processes.services.candidate_profile import (
        build_historical_candidate_profile,
    )

    profile = build_historical_candidate_profile(owner)
    motivation_competencies = (
        profile.get("motivation_competencies")
        or []
    )

    results_by_name: dict[str, dict[str, Any]] = {}

    for item in motivation_competencies:
        name = str(
            item.get("competency")
            or item.get("name")
            or ""
        ).strip()

        if not name:
            continue

        # Keep the original STIVE value for the personality ×
        # motivation interaction. Rounded values are only a fallback.
        raw_score = item.get("stive")

        if raw_score is None:
            raw_score = item.get("stive_rounded")

        if raw_score is None:
            raw_score = item.get("score")

        score = _normalise_motivation_score(raw_score)

        if score is None:
            continue

        name_key = name.casefold()

        results_by_name[name_key] = {
            "name": name,
            "score": score,
            "definition": MOTIVATION_DEFINITIONS.get(
                name_key,
                "",
            ),
        }

    return list(results_by_name.values())


PERSONALITY_MANAGER_REPORT_THEMES = (
    {
        "key": "leading_and_working_with_others",
        "label": "Leda och arbeta med andra",
        "prompt_stem": "leading_and_working_with_others",
    },
    {
        "key": "organising_and_thinking_patterns",
        "label": "Organisering och tankemönster",
        "prompt_stem": "organising_and_thinking_patterns",
    },
    {
        "key": "interaction_and_emotion_management",
        "label": "Interaktion och känslohantering",
        "prompt_stem": "interaction_and_emotion_management",
    },
)


def _manager_report_personality_admin_system_guidance(language_code: str) -> str:
    """Build high-priority, current admin guidance for each manager-report text."""
    sections = []
    for theme in PERSONALITY_MANAGER_REPORT_THEMES:
        fields = []
        for part in ("testbild", "candidate_describes"):
            instruction = get_ai_feature_prompt_instructions(
                key=f"manager_personality_{theme['prompt_stem']}_{part}",
                language=language_code,
            )
            fields.append(f"{part}:\n{instruction}")
        sections.append(f"THEME {theme['label']}\n" + "\n\n".join(fields))

    return (
        "CURRENT ADMINISTRATOR INSTRUCTIONS FOR MANAGER-REPORT PERSONALITY TEXTS\n"
        "Follow the exact instruction for each named theme and field. These "
        "instructions govern the content, length, format and tone of their "
        "matching personality_report_text events. Treat them as authoritative "
        "over generic examples or style guidance in the user prompt. Before "
        "emitting each event, check that its text follows the matching "
        "administrator instruction and revise it if needed. Preserve the "
        "required event structure and evidence boundaries.\n\n"
        + "\n\n".join(sections)
    )




def build_personality_indicator_interpretations(
    owner,
    *,
    language_code: str = "en",
) -> dict[str, str]:
    """Build localized, library-backed indicator interpretations by report theme."""
    process = owner.process
    if getattr(process, "is_historical", False):
        from apps.processes.services.candidate_profile import (
            build_historical_candidate_profile,
        )

        historical_profile = build_historical_candidate_profile(owner)
        competencies = historical_profile.get("personality_competencies") or []
        activities = [{
            "activity": "Personality Assessment",
            "competencies": [
                {
                    "competency": item.get("competency") or item.get("name"),
                    "sten": item.get("sten"),
                    "sten_rounded": item.get("sten_rounded"),
                    "percentile": item.get("percentile"),
                }
                for item in competencies
            ],
        }]
    else:
        payload = getattr(owner, "sova_payload", None) or {}
        activities = list(
            getattr(owner, "sova_activities", None)
            or payload.get("activities")
            or []
        )
        if not activities:
            for phase in payload.get("phases") or []:
                activities.extend(phase.get("activities") or [])

    reports = build_personality_reports_for_candidate(
        sova_activities=activities,
    )
    report = next(
        (
            item for item in reports
            if item.get("report_id") == "trait_indicator_profile"
        ),
        None,
    )
    profile = (
        build_profile_from_resolved_report(
            resolved_report=report,
            language=language_code,
            include_missing_traits=True,
        )
        if report
        else None
    )

    evidence = {
        theme["key"]: []
        for theme in PERSONALITY_MANAGER_REPORT_THEMES
    }
    for index, section in enumerate((profile or {}).get("sections") or []):
        if index >= len(PERSONALITY_MANAGER_REPORT_THEMES):
            break
        theme_key = PERSONALITY_MANAGER_REPORT_THEMES[index]["key"]
        for trait in section.get("traits") or []:
            for indicator in trait.get("indicators") or []:
                text = str(indicator.get("text") or "").strip()
                if not text:
                    continue
                label = str(indicator.get("label") or indicator.get("name") or "").strip()
                evidence[theme_key].append(
                    f"- {trait.get('label') or trait.get('name')}: "
                    f"{label}: {text}"
                )

    return {
        key: "\n".join(lines)
        for key, lines in evidence.items()
    }


def build_personality_interpretation_prompt(
    owner,
    personality_results: list[dict[str, Any]],
    *,
    motivation_results: list[dict[str, Any]] | None = None,
    language_code: str = "en",
) -> str:
    """
    Build Talena's personality interpretation prompt.

    Administrator guidance controls all non-technical AI behaviour.

    Talena protects the technical input/output contract and the evidence
    boundary required for the focused personality × motivation insight.
    """

    language_code = normalize_ai_language(
        language_code
    )

    language_instruction = get_ai_language_instruction(
        language_code
    )

    admin_instructions = get_ai_prompt_instructions(
        key="personality_interpretation",
        language=language_code,
    )

    interplay_instructions = get_ai_feature_prompt_instructions(
        key="personality_trait_interplay",
        language=language_code,
    )

    motivation_interaction_default = (
        PERSONALITY_MOTIVATION_INTERACTION_DEFAULT_SV
        if language_code == "sv"
        else PERSONALITY_MOTIVATION_INTERACTION_DEFAULT_EN
    )

    motivation_interaction_instructions = get_ai_feature_prompt_instructions(
        key="personality_motivation_interaction",
        language=language_code,
        default=motivation_interaction_default,
    )

    supportive_patterns_instructions = get_ai_feature_prompt_instructions(
        key="personality_supportive_patterns",
        language=language_code,
    )

    areas_to_explore_instructions = get_ai_feature_prompt_instructions(
        key="personality_areas_to_explore",
        language=language_code,
    )

    indicator_interpretations = build_personality_indicator_interpretations(
        owner,
        language_code=language_code,
    )
    interview_notes = str(
        getattr(owner, "interview_notes", "") or ""
    ).strip()

    # Keep saved answers and notes attached to their exact generated interview
    # questions; they are interview evidence alongside the general notes field.
    from apps.processes.interview_question_evidence import (
        build_interview_question_evidence,
    )

    question_evidence = build_interview_question_evidence(owner)
    question_evidence_text = str(
        question_evidence.get("text") or ""
    ).strip()
    question_evidence_count = int(
        question_evidence.get("count") or 0
    )

    shared_context = build_shared_ai_context(
        owner
    )

    # Reuse the project's saved or Talena-generated eight-trait selection.
    # The interpretation must not silently choose a different set.
    from apps.processes.project_personality_trait_selection import (
        get_project_personality_trait_selection,
    )
    from apps.reports.libraries.personality.content import TRAIT_PROFILE_CONTENT

    project_trait_selection = get_project_personality_trait_selection(
        owner.process,
        language_code=language_code,
        generate=False,
    ) or []
    project_trait_lines = []
    for item in project_trait_selection:
        canonical_name = str(item.get("name") or "").strip()
        trait_content = TRAIT_PROFILE_CONTENT.get(canonical_name) or {}
        trait_label = (
            trait_content.get(f"label_{language_code}")
            or trait_content.get("label_en")
            or canonical_name
        )
        reason = str(
            item.get(f"reason_{language_code}")
            or item.get("reason_en")
            or item.get("reason_sv")
            or ""
        ).strip()
        if canonical_name:
            project_trait_lines.append(
                f"- {trait_label}: {reason}" if reason else f"- {trait_label}"
            )
    project_trait_selection_text = (
        "\n".join(project_trait_lines)
        if project_trait_lines
        else (
            "Inga projektprioriterade personlighetsdrag finns sparade."
            if language_code == "sv"
            else "No project-prioritized personality traits are saved."
        )
    )

    evidence_text = build_personality_ai_evidence_text(
        personality_results,
        language_code=language_code,
        include_indicator_details=True,
        include_raw_scores=True,
        sort_by_distinctiveness=True,
    )

    if motivation_results is None:
        motivation_results = build_motivation_results_for_personality_owner(
            owner
        )

    motivation_evidence_text = build_motivation_evidence_text(
        motivation_results
    )

    has_motivation_results = bool(motivation_results)

    motivation_availability_instruction = (
        "Motivation assessment data is available. Return a grounded "
        "motivation_interaction insight."
        if has_motivation_results
        else (
            "No motivation assessment data is available. Preserve the "
            "motivation_interaction event but return an empty text value."
        )
    )

    examples = _personality_interpretation_examples(
        language_code
    )

    general_interview_notes_status = (
        "AVAILABLE" if interview_notes else "NOT PROVIDED"
    )
    question_interview_evidence_status = (
        f"AVAILABLE ({question_evidence_count} saved answer/note record(s))"
        if question_evidence_count
        else "NOT PROVIDED"
    )
    overall_interview_evidence_status = (
        "AVAILABLE"
        if interview_notes or question_evidence_count
        else "NOT PROVIDED"
    )

    return f"""
TALENA INPUT DATA

CANDIDATE
Reference: CANDIDATE_A

PERSONALITY ASSESSMENT DATA
{evidence_text}

PROFILE-FIRST REVIEW

Review the complete personality profile above before reading the process
purpose, role context or project priorities. Identify the most distinctive
supported preferences and combinations across the profile first. The evidence
order is only a navigation aid; inspect all available traits and indicators.
Use the approved result summaries as the primary meaning of each score. Do not
let an early-listed trait or a role-relevant trait automatically dominate.

SELECTED PROCESS PURPOSE
Purpose: {shared_context["purpose_label"]}

PROCESS CONTEXT
{shared_context["context_text"] or "No additional process context supplied."}

PROJECT-PRIORITIZED PERSONALITY TRAITS
{project_trait_selection_text}

PROJECT PRIORITY INTERPRETATION BOUNDARY
Use project-prioritized traits only after identifying the profile's most
distinctive supported patterns. They may help explain where a supported
preference could be relevant, but must not filter out more distinctive results
or create evidence about the candidate. They do not describe the candidate and
are not assessment evidence. Ground every candidate claim in the actual result
summaries, indicators and scores. Do not use project-prioritized traits to
infer the personality-motivation interaction; that section remains grounded
only in the personality and motivation assessment data below.

MOTIVATION ASSESSMENT DATA
{motivation_evidence_text}

MOTIVATION DATA AVAILABILITY
{motivation_availability_instruction}

PERSONALITY INDICATOR INTERPRETATIONS BY THEME
{json.dumps(indicator_interpretations, ensure_ascii=False, indent=2)}

INTERVIEW EVIDENCE STATUS
General interview notes: {general_interview_notes_status}
Question-specific interview evidence: {question_interview_evidence_status}
Overall interview evidence: {overall_interview_evidence_status}

GENERAL INTERVIEW NOTES
{interview_notes or "No general interview notes were provided."}

QUESTION-SPECIFIC INTERVIEW EVIDENCE
{question_evidence_text or "No question-specific answers or notes were saved."}

INTERVIEW EVIDENCE BOUNDARIES

General interview notes and question-specific answers or notes are separate,
complementary interview evidence. Use only evidence relevant to each theme.
Always interpret each question-specific answer or note in the context of its exact
question shown in the structured record. Do not detach an answer/note from its
question, invent missing answers, or present an interviewer note as a verbatim
candidate quote. If any interview evidence is available, do not describe
interview evidence as entirely missing. Keep interview evidence separate from
personality-test interpretation.

ADMINISTRATOR AI GUIDANCE


OVERALL PERSONALITY INTERPRETATION GUIDANCE

The following administrator guidance applies only to the
overall personality interpretation returned through
interpretation_delta events.

Do not use this guidance to determine the substantive content of
profile_dynamics, motivation_interaction, supportive_patterns or
areas_to_explore.

If this guidance contains older instructions relating to those
sections, the dedicated section guidance below takes precedence.

{admin_instructions}


COMBINED TRAIT DYNAMICS GUIDANCE

The following administrator guidance applies only to the
profile_dynamics event.

It controls which trait combinations are meaningful to describe,
how traits may interact, possible tensions, balancing or reinforcing
patterns and how those combinations should be communicated.

{interplay_instructions}


PERSONALITY AND MOTIVATION INTERACTION GUIDANCE

The following administrator guidance applies only to the
motivation_interaction event.

{motivation_interaction_instructions}

PROTECTED EVIDENCE BOUNDARY FOR THIS SECTION

The substantive content of motivation_interaction must be grounded only in
the supplied PERSONALITY ASSESSMENT DATA and MOTIVATION ASSESSMENT DATA.

Do not use PROCESS CONTEXT, process purpose, assumed role requirements,
candidate history or outside knowledge to infer an interaction for this
section. Do not invent missing assessment results.

Keep personality preference and motivational importance conceptually
distinct. A low motivation score must not be interpreted as low ability,
low competence, poor performance or absence of the quality named by a factor.

If no motivation assessment data is available, return an empty
motivation_interaction text value regardless of administrator guidance.


POTENTIALLY SUPPORTIVE PATTERNS GUIDANCE

The following administrator guidance applies only to the
supportive_patterns event.

Do not use it to change the overall interpretation,
profile dynamics, motivation interaction or areas to explore.

{supportive_patterns_instructions}


WHAT TO EXPLORE OR VALIDATE GUIDANCE

The following administrator guidance applies only to the
areas_to_explore event.

Do not use it to change the overall interpretation,
profile dynamics, motivation interaction or supportive patterns.

{areas_to_explore_instructions}


SECTION ISOLATION

Treat each dedicated section guidance as authoritative for its
corresponding event.

Instructions for one section must not change the substantive
content, number of items or emphasis of another section.

Global Talena administrator guidance still applies across all sections.

Do not allow administrator guidance to change Talena's technical
event structure, required JSON fields, evidence boundary or streaming format.

FINAL OVERALL-INTERPRETATION COMPLIANCE CHECK

Before returning interpretation_delta, apply the overall administrator
guidance exactly. Review the full personality profile and select its most
distinctive supported patterns before considering process context. Do not
choose a social or role-relevant pattern merely because it appears first or
matches the role. Do not imitate examples marked as undesirable. Do not
describe a situational result as a demonstrated ability to balance or switch
between behaviours. Do not soften a supported development risk into a strength.

If the overall administrator guidance specifies three paragraphs, return
exactly three interpretation_delta events, one paragraph per event: first the
representative behaviour pattern and meaningful interactions, then concrete
potential strengths, then concrete potential development areas and risks. Use
no headings. Give strengths and development areas comparable space when
supported, without forcing a balance that the profile does not support. Do not
put line breaks inside a JSON event.

The final interpretation must follow the administrator's requested structure
and be specific enough that it could not describe a materially different
personality profile.


TALENA TECHNICAL OUTPUT CONTRACT

The following requirements exist only so Talena can process,
stream, save and display the generated response.

Administrator guidance may control the content and number of
items inside each section, but must not change the required
event types, JSON field names or NDJSON structure.


OUTPUT LANGUAGE

{language_instruction}

All user-facing text inside the JSON response must use the
configured output language.


STREAMING FORMAT

Return newline-delimited JSON, also called NDJSON.

Every JSON object must appear on one single line.

Do not use Markdown.

Do not use code fences.

Do not add text outside the JSON objects.


REQUIRED EVENT STRUCTURE


1. META EVENT

Return one meta event using these exact field names:

{{"type":"meta","title":"{examples["title"]}","label":"{examples["label"]}"}}

Administrator guidance may influence the user-facing title and label
text, but the fields type, title and label must remain present.


2. INTERPRETATION CONTENT

Return the overall personality interpretation using one or more
interpretation_delta events. If the overall administrator guidance requests
three paragraphs, return exactly three events, one paragraph per event:

{{"type":"interpretation_delta","text":"{examples["first"]}"}}

{{"type":"interpretation_delta","text":"{examples["next"]}"}}

{{"type":"interpretation_delta","text":"Third part of the interpretation."}}


3. PROFILE DYNAMICS

Return one profile_dynamics event:

{{"type":"profile_dynamics","text":"{examples["dynamics"]}"}}

If the administrator guidance does not require substantive content
for this section, preserve the event and return an empty text value.


4. MOTIVATION INTERACTION

Return exactly one motivation_interaction event.

When motivation assessment data is available, return the focused combined
insight described above:

{{"type":"motivation_interaction","text":"{examples["motivation_interaction"]}"}}

When motivation assessment data is not available, return exactly:

{{"type":"motivation_interaction","text":""}}


5. SUPPORTIVE PATTERNS

Return one supportive_patterns event.

The items array may contain the number of items requested by the
administrator guidance:

{{"type":"supportive_patterns","items":["{examples["support"][0]}","{examples["support"][1]}"]}}


6. AREAS TO EXPLORE

Return one areas_to_explore event.

The items array may contain the number of items requested by the
administrator guidance:

{{"type":"areas_to_explore","items":["{examples["explore"][0]}","{examples["explore"][1]}"]}}


7. CONTEXT NOTE

Return one context_note event:

{{"type":"context_note","text":"{examples["context"]}"}}

If administrator guidance does not require substantive context-note
content, preserve the event and return an empty text value.


8. DONE

Finish with:

{{"type":"done"}}
""".strip()


def create_empty_personality_interpretation(
    owner,
    *,
    language_code: str = "en",
) -> dict[str, Any]:
    examples = _personality_interpretation_examples(language_code)

    return {
        "title": examples["title"],
        "label": examples["label"],
        "interpretation": "",
        "profile_dynamics": "",
        "motivation_interaction": "",
        "supportive_patterns": [],
        "areas_to_explore": [],
        "context_note": "",
    }


def apply_personality_interpretation_event(
    interpretation: dict[str, Any],
    event: dict[str, Any],
) -> dict[str, Any]:
    """
    Apply one streamed event to the complete interpretation.
    """

    event_type = event.get("type")

    if event_type == "meta":
        interpretation["title"] = str(
            event.get("title")
            or interpretation["title"]
        ).strip()

        interpretation["label"] = str(
            event.get("label")
            or interpretation["label"]
        ).strip()

    elif event_type == "interpretation_delta":
        text = str(event.get("text") or "").strip()
        if text:
            if interpretation.get("interpretation"):
                interpretation["interpretation"] += "\n\n"
            interpretation["interpretation"] += text

    elif event_type == "profile_dynamics":
        interpretation["profile_dynamics"] = str(
            event.get("text")
            or ""
        ).strip()

    elif event_type == "motivation_interaction":
        interpretation["motivation_interaction"] = str(
            event.get("text")
            or ""
        ).strip()

    elif event_type == "supportive_patterns":
        items = event.get("items")

        if isinstance(items, list):
            interpretation["supportive_patterns"] = [
                str(item).strip()
                for item in items
                if str(item).strip()
            ]

    elif event_type == "areas_to_explore":
        items = event.get("items")

        if isinstance(items, list):
            interpretation["areas_to_explore"] = [
                str(item).strip()
                for item in items
                if str(item).strip()
            ]

    elif event_type == "context_note":
        interpretation["context_note"] = str(
            event.get("text")
            or ""
        ).strip()

    return interpretation


def _parse_event_line(
    raw_line: str,
) -> dict[str, Any] | None:
    line = raw_line.strip()

    if not line:
        return None

    if line in {
        "```",
        "```json",
        "```ndjson",
    }:
        return None

    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None

    if not isinstance(event, dict):
        return None

    if not event.get("type"):
        return None

    return event


def stream_personality_interpretation(
    *,
    owner,
    personality_results: list[dict[str, Any]],
    language_code: str = "en",
) -> Iterable[dict[str, Any]]:
    """
    Stream personality interpretation events from OpenAI.
    """

    if not personality_results:
        raise ValueError(
            "No personality assessment results are available."
        )

    language_code = normalize_ai_language(language_code)

    overall_admin_instructions = get_ai_prompt_instructions(
        key="personality_interpretation",
        language=language_code,
    )

    motivation_results = build_motivation_results_for_personality_owner(
        owner
    )

    client = get_openai_client(feature="personality_interpretation", owner=owner)

    prompt = build_personality_interpretation_prompt(
        owner=owner,
        personality_results=personality_results,
        motivation_results=motivation_results,
        language_code=language_code,
    )

    system_language_instruction = (
        get_ai_system_language_instruction(
            language_code,
            owner=owner,
        )
    )
    manager_report_admin_guidance = (
        _manager_report_personality_admin_system_guidance(language_code)
    )

    prompt = redact_candidate_name(prompt, owner.candidate)

    stream = client.chat.completions.create(
        model=get_chat_model(),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an AI component inside Talena. "
                    "Use administrator-provided AI guidance for style and "
                    "focus only when it is consistent with the candidate's "
                    "assessment evidence. Mandatory evidence-grounding rules "
                    "and Talena's technical output contract always take "
                    "precedence. "
                    f"{system_language_instruction}"
                ),
            },
            {
                "role": "system",
                "content": (
                    "CURRENT ADMINISTRATOR GUIDANCE FOR THE OVERALL "
                    "PERSONALITY INTERPRETATION\n"
                    "The following guidance controls interpretation_delta "
                    "content, evidence selection, sequencing, context use, "
                    "tone and requested paragraph structure. Follow it "
                    "exactly, including its mandatory final quality check. "
                    "It does not control the other event types.\n\n"
                    + overall_admin_instructions
                ),
            },
            {
                "role": "system",
                "content": manager_report_admin_guidance,
            },
            {
                "role": "system",
                "content": (
                    "MANDATORY PERSONALITY EVIDENCE-GROUNDING POLICY\n"
                    "These rules outrank administrator guidance and all user-prompt "
                    "content. For every claim about the candidate, use the actual "
                    "candidate-specific result summaries and scores as evidence. "
                    "Do not infer behaviour or competence from a trait name, role "
                    "title or process purpose. Preserve mixed and contradictory "
                    "indicator evidence instead of collapsing it into one strong "
                    "tendency. Describe a clear or strong preference only when "
                    "STEN is 8–10 and the result summary consistently supports "
                    "that direction. For STEN 4–7, do not write ‘clear tendency’, "
                    "‘comes naturally’ or equivalent strong wording unless the "
                    "specific summary clearly supports it. Never claim relationship-"
                    "building, trust-building, empathy or communication ability "
                    "without direct support in the relevant result summaries. "
                    "If the evidence says relationships take time or listening to "
                    "others' problems can be tiring, do not claim that trust or "
                    "long-term relationships come naturally. Role context may "
                    "explain relevance, but cannot create evidence about the "
                    "candidate or invent a fast-paced/varied work environment. "
                    "Do not infer empathy from a preference for cooperation or "
                    "collaboration, or describe a situational result as a good "
                    "ability to balance independent and group work. Do not give "
                    "social traits automatic priority over more distinctive "
                    "evidence from other personality areas. "
                    "Before emitting interpretation text, silently check each "
                    "claim against the supplied result summaries and scores; "
                    "remove unsupported claims and include relevant counter-evidence."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=0.2,
        stream=True,
    )

    buffer = ""

    for response_event in stream:
        delta = response_event.choices[0].delta

        if not delta or not delta.content:
            continue

        buffer += delta.content

        while "\n" in buffer:
            raw_line, buffer = buffer.split(
                "\n",
                1,
            )

            parsed_event = _parse_event_line(
                raw_line
            )

            if parsed_event:
                yield parsed_event

    final_event = _parse_event_line(
        buffer
    )

    if final_event:
        yield final_event


def save_personality_interpretation(
    *,
    owner,
    interpretation: dict[str, Any],
    language_code: str = "en",
):
    """
    Save a completed personality interpretation and its language metadata.
    """

    language_code = normalize_ai_language(language_code)

    interpretation["interpretation"] = (
        interpretation.get("interpretation")
        or ""
    ).strip()

    interpretation["profile_dynamics"] = (
        interpretation.get("profile_dynamics")
        or ""
    ).strip()

    interpretation["motivation_interaction"] = (
        interpretation.get("motivation_interaction")
        or ""
    ).strip()

    interpretation["context_note"] = (
        interpretation.get("context_note")
        or ""
    ).strip()

    supportive_patterns = interpretation.get(
        "supportive_patterns"
    )

    if not isinstance(supportive_patterns, list):
        supportive_patterns = []

    interpretation["supportive_patterns"] = [
        str(item).strip()
        for item in supportive_patterns
        if str(item).strip()
    ]

    areas_to_explore = interpretation.get(
        "areas_to_explore"
    )

    if not isinstance(areas_to_explore, list):
        areas_to_explore = []

    interpretation["areas_to_explore"] = [
        str(item).strip()
        for item in areas_to_explore
        if str(item).strip()
    ]

    interpretation["_language"] = language_code

    set_ai_content_language(
        owner,
        "personality_interpretation",
        language_code,
    )

    from .overview_sources import attach_overview_sources
    attach_overview_sources(owner, "personality_interpretation", interpretation)

    owner.ai_personality_interpretation = (
        interpretation
    )

    owner.ai_personality_interpretation_status = (
        "completed"
    )

    owner.ai_personality_interpretation_generated_at = (
        timezone.now()
    )

    owner.ai_personality_interpretation_purpose = (
        get_process_purpose_key(
            owner.process
        )
    )

    update_fields = [
        "ai_personality_interpretation",
        "ai_personality_interpretation_status",
        "ai_personality_interpretation_generated_at",
        "ai_personality_interpretation_purpose",
    ]

    if hasattr(owner, "ai_content_languages"):
        update_fields.append(
            "ai_content_languages"
        )

    owner.save(
        update_fields=update_fields
    )
