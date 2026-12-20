from __future__ import annotations

from .candidate_name_privacy import redact_candidate_name

import json
import re
from typing import Any, Iterable

from .shared_context import (
    build_shared_ai_context,
    get_process_purpose_key,
)
from django.utils import timezone

from .openai_client import get_openai_client, get_chat_model
from .language import (
    get_ai_language_instruction,
    get_ai_system_language_instruction,
    get_purpose_fit_output_examples,
    normalize_ai_language,
    set_ai_content_language,
)

from .prompt_templates import (
    get_ai_prompt_instructions,
    get_ai_feature_prompt_instructions,
)

from .motivation_interpretation import (
    get_motivation_factor_display_name,
    build_motivation_top_three_evidence,
)
from apps.processes.services.cognitive_insights import (
    build_owner_cognitive_ai_evidence,
)
from .personality_ai_evidence import (
    build_owner_personality_ai_evidence_text,
    build_owner_personality_sten_inventory_text,
)

# Talena AI Overview language batch 1


PURPOSE_FIT_TITLES = {
    # Recruitment
    "hiring": "Role fit",
    "recruitment": "Role fit",

    # Role matching
    "role_match": "Role alignment",
    "internal_role_match": "Role alignment",

    # Leadership
    "leadership_potential": "Leadership potential fit",
    "leader_development": "Leadership development focus",

    # Development
    "employee_development": "Development fit",
    "career_path": "Development fit",

    # Onboarding
    "onboarding": "Onboarding fit",

    # Team
    "team_development": "Team contribution",

    # Change
    "reorganisation": "Change and transition fit",
    "reorganization": "Change and transition fit",
}


ALLOWED_RECOMMENDATIONS = {
    "Strong alignment",
    "Potential alignment",
    "Mixed alignment",
    "Limited alignment",
    "Insufficient context",
}


ALLOWED_CONFIDENCE_LEVELS = {
    "Low",
    "Medium",
    "High",
}




def get_purpose_fit_title(process) -> str:
    purpose_key = get_process_purpose_key(
        process
    )

    return PURPOSE_FIT_TITLES.get(
        purpose_key,
        "Purpose fit",
    )


def purpose_supports_fit(process) -> bool:
    """
    AI Overview is available for every active process.

    When no specific purpose is selected, Talena should generate
    a general assessment-based overview instead of a purpose-specific
    interpretation.
    """
    return True


def _has_score(competency: dict[str, Any]) -> bool:
    return any(
        competency.get(field_name) is not None
        for field_name in (
            "score",
            "sten",
            "sten_rounded",
            "stive",
            "stive_rounded",
            "percentile",
        )
    )


def _assessment_activity_evidence_label(value: Any) -> str:
    """Replace Sova's internal activity codes with readable assessment labels."""
    activity = str(value or "").strip()
    normalized = activity.casefold().replace("_", " ").replace("-", " ")
    padded = f" {normalized} "

    if "motivation" in normalized or " mq " in padded:
        return "Motivation"
    if "personality" in normalized or " pq " in padded:
        return "Personality"
    if "verbal" in normalized:
        return "Verbal reasoning"
    if "numerical" in normalized or "numeric" in normalized:
        return "Numerical reasoning"
    if "logical" in normalized:
        return "Logical reasoning"
    if "team" in normalized:
        return "Team styles"

    # Opaque Sova keys should never be exposed as assessment evidence labels.
    if "_" in activity or any(character.isdigit() for character in activity):
        return "Assessment results"
    return activity or "Assessment results"


def build_assessment_evidence(
    invitation,
    *,
    language_code: str = "en",
) -> tuple[str, int]:
    """
    Build compact assessment evidence for the AI prompt.

    Returns:
        tuple:
        - formatted assessment evidence
        - number of assessment types containing real results
    """

    # ---------------------------------------------------------
    # HISTORICAL CANDIDATE
    # ---------------------------------------------------------
    #
    # Historical candidates do not have sova_activities.
    # Their imported Sova results are instead normalised through
    # build_historical_candidate_profile().
    #
    if getattr(
        invitation.process,
        "is_historical",
        False,
    ):
        from apps.processes.services.candidate_profile import (
            build_historical_candidate_profile,
        )

        profile = build_historical_candidate_profile(
            invitation
        )

        assessment_sections = []
        completed_result_types = 0

        def add_competency_section(
            title,
            competencies,
        ):
            nonlocal completed_result_types

            result_lines = []

            for competency in competencies or []:
                name = (
                    competency.get("competency")
                    or competency.get("name")
                    or "Unnamed competency"
                )
                if "motivation" in title.casefold():
                    name = get_motivation_factor_display_name(
                        name,
                        language_code=language_code,
                    )

                score_parts = []

                sten = competency.get("sten_rounded")
                if sten is None:
                    sten = competency.get("sten")

                # Prefer precise STIVE; rounded values are fallback only.
                stive = competency.get("stive")
                if stive is None:
                    stive = competency.get("stive_rounded")

                percentile = competency.get("percentile")

                if sten is not None:
                    score_parts.append(
                        f"sten {sten}"
                    )

                if stive is not None:
                    score_parts.append(
                        f"stive {stive}"
                    )

                if percentile is not None:
                    score_parts.append(
                        f"percentile {percentile}"
                    )

                if score_parts:
                    result_lines.append(
                        f"- {name}: "
                        f"{', '.join(score_parts)}"
                    )

            if result_lines:
                assessment_sections.append(
                    f"{title}:\n"
                    + "\n".join(result_lines)
                )

                completed_result_types += 1

        # Personality
        add_competency_section(
            "Personality",
            profile.get(
                "personality_competencies",
                [],
            ),
        )

        # Team styles
        add_competency_section(
            "Team styles",
            profile.get(
                "team_style_scores",
                [],
            ),
        )

        # Motivation
        add_competency_section(
            "Motivation",
            profile.get(
                "motivation_competencies",
                [],
            ),
        )

        # Cognitive abilities
        ability_results = (
            profile.get("ability_results")
            or {}
        )

        ability_lines = []

        for ability_key, ability in ability_results.items():
            if not ability:
                continue

            percentile = ability.get("percentile")

            if percentile is None:
                percentile = ability.get("value")

            if percentile is None:
                continue

            ability_lines.append(
                f"- {ability_key.title()}: "
                f"percentile {percentile}"
            )

        if ability_lines:
            assessment_sections.append(
                "Cognitive abilities:\n"
                + "\n".join(ability_lines)
            )

            completed_result_types += 1

        if not assessment_sections:
            return (
                "No completed assessment results were available.",
                0,
            )

        return (
            "\n\n".join(assessment_sections),
            completed_result_types,
        )

    # ---------------------------------------------------------
    # ACTIVE CANDIDATE
    # ---------------------------------------------------------

    activities = invitation.sova_activities or []
    assessment_sections = []
    completed_result_types = 0

    for activity in activities:
        activity_name = _assessment_activity_evidence_label(
            activity.get("activity")
        )

        competencies = activity.get("competencies") or []

        scored_competencies = [
            competency
            for competency in competencies
            if _has_score(competency)
        ]

        if not scored_competencies:
            continue

        completed_result_types += 1
        result_lines = []

        for competency in scored_competencies:
            competency_name = (
                competency.get("competency")
                or competency.get("name")
                or "Unnamed competency"
            )
            if activity_name == "Motivation":
                competency_name = get_motivation_factor_display_name(
                    competency_name,
                    language_code=language_code,
                )

            score_parts = []

            sten = competency.get("sten_rounded")
            if sten is None:
                sten = competency.get("sten")

            # Prefer precise STIVE; rounded values are fallback only.
            stive = competency.get("stive")
            if stive is None:
                stive = competency.get("stive_rounded")

            percentile = competency.get("percentile")

            if sten is not None:
                score_parts.append(f"sten {sten}")

            if stive is not None:
                score_parts.append(f"stive {stive}")

            if percentile is not None:
                score_parts.append(
                    f"percentile {percentile}"
                )

            if score_parts:
                result_lines.append(
                    f"- {competency_name}: "
                    f"{', '.join(score_parts)}"
                )

        if result_lines:
            assessment_sections.append(
                f"{activity_name}:\n"
                + "\n".join(result_lines)
            )

    if not assessment_sections:
        return (
            "No completed assessment results were available.",
            0,
        )

    return (
        "\n\n".join(assessment_sections),
        completed_result_types,
    )


def calculate_max_confidence(
    *,
    context_data: dict[str, Any],
    assessment_type_count: int,
) -> str:
    """
    Set the maximum confidence the AI is allowed to use.

    Confidence reflects the amount of relevant evidence, not how
    strongly the candidate appears aligned.
    """

    context_field_count = len(context_data)

    if context_field_count == 0:
        return "Low"

    if (
        context_field_count >= 4
        and assessment_type_count >= 2
    ):
        return "High"

    return "Medium"

def build_purpose_fit_prompt(
    invitation,
    *,
    language_code: str = "en",
) -> str:
    """
    Build Talena's AI Overview prompt.

    Administrator guidance controls all non-technical analysis,
    synthesis, interpretation and communication decisions.

    Talena protects only input plumbing and the technical
    response/output contract.
    """

    language_code = normalize_ai_language(
        language_code
    )

    language_instruction = get_ai_language_instruction(
        language_code
    )

    output_examples = get_purpose_fit_output_examples(
        language_code
    )

    admin_instructions = get_ai_prompt_instructions(
        key="ai_overview",
        language=language_code,
    )

    supportive_patterns_instructions = get_ai_feature_prompt_instructions(
        key="ai_overview_supportive_patterns",
        language=language_code,
    )

    areas_to_explore_instructions = get_ai_feature_prompt_instructions(
        key="ai_overview_areas_to_explore",
        language=language_code,
    )

    personality_area_guidance = {
        "leadership": get_ai_feature_prompt_instructions(
            key="ai_overview_personality_leadership",
            language=language_code,
        ),
        "organisation": get_ai_feature_prompt_instructions(
            key="ai_overview_personality_organisation",
            language=language_code,
        ),
        "interaction": get_ai_feature_prompt_instructions(
            key="ai_overview_personality_interaction",
            language=language_code,
        ),
    }

    shared_context = build_shared_ai_context(
        invitation
    )

    candidate = shared_context["candidate"]

    motivation_top_three_text = build_motivation_top_three_evidence(
        invitation,
        language_code=language_code,
        include_raw_scores=False,
    )
    cognitive_interpretation_text = build_owner_cognitive_ai_evidence(
        invitation,
        language_code=language_code,
        include_raw_scores=False,
    )
    # Use Talena's canonical personality evidence builder for this section.
    # The general evidence string may also contain appended grounding under a
    # separate heading, so extracting by section title can accidentally omit
    # the candidate's actual personality results.
    personality_assessment_text = build_owner_personality_ai_evidence_text(
        invitation,
        language_code=language_code,
        include_indicator_details=True,
        include_raw_scores=False,
    )
    personality_sten_inventory = build_owner_personality_sten_inventory_text(
        invitation,
        language_code=language_code,
    )

    if not personality_assessment_text:
        personality_assessment_text = (
            "Inga godkända personlighetstolkningar finns tillgängliga."
            if language_code == "sv"
            else "No approved personality interpretation texts are available."
        )
    if personality_sten_inventory:
        personality_assessment_text = (
            f"{personality_assessment_text}\n\n"
            f"{personality_sten_inventory}"
        )

    return f"""
TALENA INPUT DATA

CANDIDATE
Reference: CANDIDATE_A

SELECTED PROCESS PURPOSE
Purpose: {shared_context["purpose_label"]}
Purpose key: {shared_context["purpose_key"] or "No specific purpose"}

PROCESS CONTEXT
{shared_context["context_text"] or "No additional process context supplied."}

TOP THREE MOTIVATION INTERPRETATION TEXTS
{motivation_top_three_text}

COGNITIVE INTERPRETATION TEXTS
{cognitive_interpretation_text}

INTERVIEW NOTES
No interview notes or examples are provided for this overview.

APPROVED PERSONALITY AND INDICATOR INTERPRETATION TEXTS
{personality_assessment_text}


ADMINISTRATOR AI GUIDANCE


OVERALL INTERPRETATION GUIDANCE

The following administrator guidance applies only to the
overall AI Overview interpretation returned through
summary_delta events.

Do not use this guidance to determine the substantive content
of key_alignment or areas_to_verify.

If this guidance contains older instructions relating to those
sections, the dedicated section guidance below takes precedence.

{admin_instructions}


WHAT SUPPORTS THE PURPOSE GUIDANCE

The following administrator guidance applies only to the
key_alignment event.

For historical candidates this corresponds to
Potentially supportive patterns.

Do not use it to change the overall interpretation
or areas to explore.

{supportive_patterns_instructions}


WHAT TO EXPLORE OR CONSIDER GUIDANCE

The following administrator guidance applies only to the
areas_to_verify event.

Do not use it to change the overall interpretation
or supportive patterns.

{areas_to_explore_instructions}


PERSONALITY SCORE EVIDENCE RULES

Use the complete, name-bound STEN score inventory above when writing the overall
personality interpretation and all three personality area summaries. Consider
the full set of 54 indicators across all 18 parent traits; do not focus only on
the first few traits. Read each score exactly as supplied: 1 is the low end and
10 is the high end of that named scale. Never reverse a score or transfer it to
another trait. MISSING means no usable score was supplied; do not infer, replace
or borrow a value. Scores describe a position on a trait scale, not whether a
person is good or bad. Use score evidence alongside the matching candidate
summary and indicator text, and do not invent results that are absent.

OVERALL PERSONALITY SYNTHESIS PRIORITIES

For the overall interpretation, choose the most informative findings from the
candidate's actual score pattern, not from the order in which evidence appears.
Compare the scores across all 54 indicators and 18 parent traits, and prioritize
the clearest high or low results relative to the midpoint of the scale. Name the
specific traits or indicators that support each point. Give more space to the
most distinctive findings and avoid presenting average or mildly different
scores as strong preferences.

Do not default to Samverkande, Empati, or Stödjande. Mention them only when their
scores and matching candidate-specific interpretations make them among the most
informative findings. When the evidence supports it, include meaningful findings
from more than one of the three personality areas, including organising and
thinking style or interaction and emotional management. Do not force a finding
from an area when its results are missing or not distinctive.

Before writing, compare the proposed summary against the named scores. If an
approved interpretation text seems to conflict with the score direction or
strength, do not claim a stronger preference than the score supports. Do not
reuse a generic description as if it were a distinctive result.

PERSONALITY AREA SUMMARY GUIDANCE

The following three administrator prompts apply only to their matching
personality_area_summary event. Use only PERSONALITY ASSESSMENT EVIDENCE
FOR THE THREE AREA SUMMARIES. Do not use motivation, ability, process purpose,
role context or outside knowledge in these descriptions.

LEADING AND WORKING WITH OTHERS
{personality_area_guidance["leadership"]}

ORGANISING AND THINKING STYLE
{personality_area_guidance["organisation"]}

INTERACTION AND EMOTIONAL MANAGEMENT
{personality_area_guidance["interaction"]}


SECTION ISOLATION

Treat each dedicated section guidance as authoritative for its
corresponding event.

Instructions for one section must not change the substantive
content, number of items or emphasis of another section.

Global Talena administrator guidance still applies across all sections.

The context_note and suggested_next_step events remain governed
by Talena's existing overall guidance and technical contract.

Do not allow administrator guidance to change Talena's technical
event structure, required JSON fields or response format.


TALENA TECHNICAL OUTPUT CONTRACT

The following requirements exist only so Talena can process,
save and display the completed AI Overview.

Administrator guidance controls the substantive content inside
these fields.

Administrator guidance must not change the required event names,
JSON field names or NDJSON structure.


OUTPUT LANGUAGE

{language_instruction}

All user-facing text inside the JSON response must use the
configured output language.


RESPONSE FORMAT

Return newline-delimited JSON, also called NDJSON.

Every JSON object must appear on one single line.

Do not use Markdown.
Do not use code fences.
Do not add text outside the JSON objects.


REQUIRED EVENT STRUCTURE


1. META EVENT

Return:

{{"type":"meta","title":"{output_examples["title"]}","recommendation":"Insufficient context","confidence":"Low"}}

The recommendation and confidence fields are legacy technical
compatibility fields.

Always return exactly:

recommendation = "Insufficient context"
confidence = "Low"

They do not control the substantive AI Overview.


2. OVERALL INTERPRETATION

Unless administrator guidance explicitly requests a different length,
the combined text across all summary_delta events must contain 90 to
140 words. Treat this length as a requirement, not a suggestion. The
short example value below demonstrates JSON structure only; do not
imitate its length.

Return the overall interpretation using one or more
summary_delta events:

{{"type":"summary_delta","text":"{output_examples["summary_1"]}"}}


3. SUPPORTIVE / RELEVANT PATTERNS

Return one key_alignment event.

The administrator guidance determines the number of items:

{{"type":"key_alignment","items":["{output_examples["support_1"]}"]}}


4. AREAS TO EXPLORE OR CONSIDER

Return one areas_to_verify event.

The administrator guidance determines the number of items:

{{"type":"areas_to_verify","items":["{output_examples["consider_1"]}"]}}


5. SUGGESTED NEXT STEP

Return one suggested_next_step event:

{{"type":"suggested_next_step","text":"{output_examples["next_step"]}"}}

If administrator guidance does not require substantive content,
preserve the event using an empty text value.


6. CONTEXT NOTE

Return one context_note event:

{{"type":"context_note","text":"{output_examples["context_note"]}"}}

If administrator guidance does not require substantive content,
preserve the event using an empty text value.


7. PERSONALITY AREA SUMMARIES

Return exactly one personality_area_summary event for each of these area keys,
in this order: leadership, organisation, interaction. Each text must be 2–3
short sentences, use the matching administrator guidance, and describe
possible personality preferences rather than fixed behaviours. Do not include
raw scores. When the personality evidence block contains candidate results,
write a concise evidence-based summary for every area; return empty text only
when the block explicitly states that no completed personality results exist.

{{"type":"personality_area_summary","area":"leadership","text":"Short, evidence-based description."}}

{{"type":"personality_area_summary","area":"organisation","text":"Short, evidence-based description."}}

{{"type":"personality_area_summary","area":"interaction","text":"Short, evidence-based description."}}


8. DONE

Finish with:

{{"type":"done"}}
""".strip()


def create_empty_purpose_fit(invitation) -> dict[str, Any]:
    return {
        "title": get_purpose_fit_title(
            invitation.process
        ),
        "recommendation": "",
        "confidence": "",
        "summary": "",
        "key_alignment": [],
        "areas_to_verify": [],
        "suggested_next_step": "",
        "context_note": "",
        "personality_area_summaries": {
            "leadership": "",
            "organisation": "",
            "interaction": "",
        },
    }


def apply_purpose_fit_event(
    purpose_fit: dict[str, Any],
    event: dict[str, Any],
) -> dict[str, Any]:
    """
    Apply one streamed event to the complete JSON result.
    """

    event_type = event.get("type")

    if event_type == "meta":
        recommendation = event.get(
            "recommendation",
            "",
        )

        confidence = event.get(
            "confidence",
            "",
        )

        if recommendation not in ALLOWED_RECOMMENDATIONS:
            recommendation = "Insufficient context"

        if confidence not in ALLOWED_CONFIDENCE_LEVELS:
            confidence = "Low"

        purpose_fit["title"] = (
            event.get("title")
            or purpose_fit["title"]
        )

        purpose_fit["recommendation"] = recommendation
        purpose_fit["confidence"] = confidence

    elif event_type == "summary_delta":
        purpose_fit["summary"] += str(
            event.get("text") or ""
        )

    elif event_type == "key_alignment":
        items = event.get("items")

        if isinstance(items, list):
            purpose_fit["key_alignment"] = [
                str(item).strip()
                for item in items
                if str(item).strip()
            ]

    elif event_type == "areas_to_verify":
        items = event.get("items")

        if isinstance(items, list):
            purpose_fit["areas_to_verify"] = [
                str(item).strip()
                for item in items
                if str(item).strip()
            ]

    elif event_type == "personality_area_summary":
        area = event.get("area")
        if area in {"leadership", "organisation", "interaction"}:
            purpose_fit.setdefault("personality_area_summaries", {})[
                area
            ] = str(event.get("text") or "").strip()

    elif event_type == "suggested_next_step":
        purpose_fit["suggested_next_step"] = str(
            event.get("text") or ""
        ).strip()

    elif event_type == "context_note":
        purpose_fit["context_note"] = str(
            event.get("text") or ""
        ).strip()

    return purpose_fit


def _parse_event_line(
    raw_line: str,
) -> dict[str, Any] | None:
    line = raw_line.strip()

    if not line:
        return None

    # Safety in case the model adds Markdown fences.
    if line in {"```", "```json", "```ndjson"}:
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


def _parse_event_lines(response_text: str) -> list[dict[str, Any]]:
    events = []

    for raw_line in response_text.splitlines():
        parsed_event = _parse_event_line(raw_line)
        if parsed_event:
            events.append(parsed_event)

    return events


def _summary_word_count(events: list[dict[str, Any]]) -> int:
    summary_text = "".join(
        str(event.get("text") or "")
        for event in events
        if event.get("type") == "summary_delta"
    )
    return len(re.findall(r"\b[\w]+(?:[-’'][\w]+)*\b", summary_text))


def _replace_summary_events(
    events: list[dict[str, Any]],
    summary_text: str,
) -> list[dict[str, Any]]:
    updated_events = []
    replaced = False

    for event in events:
        if event.get("type") == "summary_delta":
            if not replaced:
                updated_events.append({
                    "type": "summary_delta",
                    "text": summary_text,
                })
                replaced = True
            continue

        updated_events.append(event)

    return updated_events if replaced else events


def generate_candidate_purpose_fit_events(
    invitation,
    *,
    language_code: str = "en",
) -> Iterable[dict[str, Any]]:
    """
    Request the complete AI Overview from OpenAI and yield its parsed events
    only after the full response has been generated.
    """

    if not purpose_supports_fit(invitation.process):
        raise ValueError(
            "Flexible processes do not support purpose-fit analysis."
        )

    language_code = normalize_ai_language(
        language_code
    )
    system_language_instruction = (
        get_ai_system_language_instruction(
            language_code,
            owner=invitation,
        )
    )

    client = get_openai_client(feature="purpose_fit", owner=invitation)

    prompt = build_purpose_fit_prompt(
        invitation,
        language_code=language_code,
    )

    prompt = redact_candidate_name(prompt, invitation.candidate)

    system_message = (
        "You are an AI component inside Talena. "
        "Follow the administrator-provided AI guidance for "
        "all non-technical assessment analysis, synthesis, "
        "interpretation and communication decisions. "
        "Follow Talena's technical output contract exactly, "
        "including required JSON field names, event types "
        "and response format. "
        f"{system_language_instruction}"
    )
    messages = [
        {
            "role": "system",
            "content": system_message,
        },
        {
            "role": "user",
            "content": prompt,
        },
    ]


    completion = client.chat.completions.create(
        model=get_chat_model(),
        messages=messages,
        temperature=0.2,
        stream=False,
    )

    response_text = (
        completion.choices[0].message.content or ""
    )
    events = _parse_event_lines(response_text)

    if (
        any(event.get("type") == "summary_delta" for event in events)
        and _summary_word_count(events) < 90
    ):
        repair_messages = messages + [
            {
                "role": "assistant",
                "content": response_text,
            },
            {
                "role": "user",
                "content": (
                    "The combined overall interpretation is below "
                    "the required length. Expand only the overall "
                    "interpretation to 90–140 words unless the administrator "
                    "guidance explicitly requests a different length; in that "
                    "case, follow its length. Use the assessment evidence "
                    "and guidance already provided. "
                    "Do not invent facts or repeat the later point lists. "
                    "Return exactly one valid NDJSON summary_delta object "
                    "and no other output."
                ),
            },
        ]
        repair_completion = client.chat.completions.create(
            model=get_chat_model(),
            messages=repair_messages,
            temperature=0.2,
            stream=False,
            max_tokens=500,
        )
        repair_text = (
            repair_completion.choices[0].message.content or ""
        )
        repair_events = _parse_event_lines(repair_text)
        repaired_summary = "".join(
            str(event.get("text") or "")
            for event in repair_events
            if event.get("type") == "summary_delta"
        )

        if (
            repaired_summary
            and _summary_word_count([{
                "type": "summary_delta",
                "text": repaired_summary,
            }]) > _summary_word_count(events)
        ):
            events = _replace_summary_events(events, repaired_summary)

    yield from events


def save_candidate_purpose_fit(
    invitation,
    purpose_fit: dict[str, Any],
    *,
    language_code: str = "en",
):
    """
    Save the completed purpose-fit interpretation.
    """

    # Talena AI Overview result language stamp batch 1
    language_code = normalize_ai_language(
        language_code
    )
    purpose_fit["_language"] = language_code

    purpose_fit["summary"] = (
        purpose_fit.get("summary")
        or ""
    ).strip()

    set_ai_content_language(
        invitation,
        "purpose_fit",
        language_code,
    )

    invitation.ai_purpose_fit = purpose_fit
    invitation.ai_purpose_fit_status = "completed"
    invitation.ai_purpose_fit_generated_at = (
        timezone.now()
    )
    invitation.ai_purpose_fit_purpose = (
        get_process_purpose_key(
            invitation.process
        )
    )

    invitation.save(update_fields=[
        "ai_purpose_fit",
        "ai_purpose_fit_status",
        "ai_purpose_fit_generated_at",
                "ai_purpose_fit_purpose",
        "ai_content_languages",
    ])