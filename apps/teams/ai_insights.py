import hashlib
import json
import re

from apps.core.ai.openai_client import get_chat_model, get_openai_client
from apps.core.ai.prompt_templates import get_ai_prompt_instructions
from apps.processes.models import HistoricalProcessCandidate, TestInvitation

from .models import TeamAIInsight
from .team_report_views import build_team_style_statistics
from .views import _accessible_candidate_ids


INSIGHT_PROMPTS = {
    "communication_styles": "team_communication_styles",
    "collaboration": "team_collaboration",
}

TEAM_STYLE_LABELS = {
    "Connector": {"sv": "Sammanhållaren", "en": "Connector"},
    "Catalyst": {"sv": "Katalysatorn", "en": "Catalyst"},
    "Director": {"sv": "Ledaren", "en": "Director"},
    "Energiser": {"sv": "Motivator", "en": "Energiser"},
    "Architect": {"sv": "Arkitekten", "en": "Architect"},
    "Harmoniser": {"sv": "Harmoniseraren", "en": "Harmoniser"},
    "Analyst": {"sv": "Analytikern", "en": "Analyst"},
    "Auditor": {"sv": "Granskaren", "en": "Auditor"},
}


def normalize_language(language):
    return "sv" if str(language or "").lower().startswith("sv") else "en"


def _individual_team_style_results(member_profiles, language):
    """Return accessible individual team-style scores without candidate identifiers."""
    results = []
    for index, member in enumerate(member_profiles, start=1):
        available = [
            score for score in member.get("scores") or []
            if score.get("score") is not None
        ]
        missing_styles = [
            TEAM_STYLE_LABELS.get(
                score.get("style"), {}
            ).get(language, score.get("style"))
            for score in member.get("scores") or []
            if score.get("score") is None
        ]
        results.append({
            "person": f"Person {index}",
            "has_usable_results": bool(available),
            "results": [
                {
                    "style": TEAM_STYLE_LABELS.get(score.get("style"), {}).get(
                        language, score.get("style")
                    ),
                    "value": score.get("score"),
                    "scale": "STIVE 1-5",
                }
                for score in available
            ],
            "missing_styles": missing_styles,
        })
    return results


COMMUNICATION_PREFERENCE_BUCKETS = ("prominent", "situational", "less_likely")


def _build_individual_report_communication_summary(member_profiles):
    """Aggregate communication guidance from accessible individual reports.

    Keep this anonymous: the AI insight may describe team patterns, but must not
    attribute a style or score to a particular person.
    """
    styles_by_key = {}
    members_with_report = 0

    for member in member_profiles:
        if member.get("has_scores"):
            members_with_report += 1

        profile = member.get("profile") or {}
        for style in profile.get("styles") or []:
            if not style.get("available"):
                continue

            style_key = style.get("key")
            if not style_key:
                continue

            entry = styles_by_key.setdefault(
                style_key,
                {
                    "style_key": style_key,
                    "style": style.get("title") or style_key,
                    "communication_tendency": style.get("communication_tendency", ""),
                    "members_with_style_result": 0,
                    "member_counts": {
                        bucket: 0 for bucket in COMMUNICATION_PREFERENCE_BUCKETS
                    },
                },
            )
            entry["members_with_style_result"] += 1
            preference = (style.get("relevance") or {}).get("key")
            if preference in entry["member_counts"]:
                entry["member_counts"][preference] += 1

    return {
        "members_with_individual_report": members_with_report,
        "members_missing_individual_report": max(
            0, len(member_profiles) - members_with_report
        ),
        "styles": sorted(
            styles_by_key.values(),
            key=lambda item: item["style"],
        ),
    }


GOAL_LABELS = {
    "understand_collaboration": {
        "sv": "Förstå hur vi samarbetar",
        "en": "Understand how we collaborate",
    },
    "develop_communication": {
        "sv": "Utveckla vår kommunikation",
        "en": "Develop our communication",
    },
    "discover_strengths": {
        "sv": "Upptäcka styrkor och utvecklingsområden",
        "en": "Discover strengths and development areas",
    },
    "support_team_development": {
        "sv": "Stödja teamets utveckling",
        "en": "Support the team’s development",
    },
}


def build_team_insight_input(
    team,
    accessible_processes,
    language="en",
    include_individual_communication=False,
    include_individual_team_style_results=False,
):
    language = normalize_language(language)
    process_ids = list(accessible_processes.values_list("id", flat=True))
    accessible_ids = _accessible_candidate_ids(accessible_processes)
    memberships = list(
        team.memberships.filter(candidate_id__in=accessible_ids)
        .order_by("candidate_id")
        .values_list("candidate_id", flat=True)
    )
    member_ids = set(memberships)

    stats = build_team_style_statistics(
        team,
        candidate_ids=member_ids,
        process_ids=process_ids,
    )
    available_styles = [
        {
            "style": row["style"],
            "team_average": row["average"],
            "members_with_score": row["count"],
        }
        for row in stats["average_rows"]
        if row["average"] is not None
    ]

    prompt_context = {
        "team_goals": [
            GOAL_LABELS.get(goal, {}).get(language, goal)
            for goal in (team.goals or [])
        ],
        "team_description": team.description or "",
        "team_context": team.context or "",
        "team_member_count": len(member_ids),
        "members_with_usable_assessment_results": stats["members_with_scores"],
        "members_missing_usable_assessment_results": max(
            0, len(member_ids) - stats["members_with_scores"]
        ),
        "team_style_summary": available_styles,
    }
    if include_individual_communication:
        prompt_context["anonymous_individual_report_communication_summary"] = (
            _build_individual_report_communication_summary(
                stats["member_profiles"]
            )
        )
    if include_individual_team_style_results:
        prompt_context["anonymous_individual_team_style_results"] = {
            "scale": "STIVE 1-5",
            "members": _individual_team_style_results(
                stats["member_profiles"], language
            ),
        }

    live_versions = list(
        TestInvitation.objects.filter(
            candidate_id__in=member_ids,
            process_id__in=process_ids,
            status="completed",
        ).order_by("candidate_id", "id")
        .values_list("candidate_id", "id", "created_at", "completed_at")
    )
    historical_versions = list(
        HistoricalProcessCandidate.objects.filter(
            candidate_id__in=member_ids,
            process_id__in=process_ids,
        ).order_by("candidate_id", "id")
        .values_list("candidate_id", "id", "created_at", "completed_at", "status")
    )
    signature_data = {
        "prompt_context": prompt_context,
        "member_ids": memberships,
        "live_result_versions": [
            [candidate_id, row_id, created.isoformat(), completed.isoformat() if completed else None]
            for candidate_id, row_id, created, completed in live_versions
        ],
        "historical_result_versions": [
            [candidate_id, row_id, created.isoformat(), completed.isoformat() if completed else None, status]
            for candidate_id, row_id, created, completed, status in historical_versions
        ],
        "anonymous_result_vectors": sorted(
            [
                [score["style"], score["score"]]
                for score in profile["scores"]
                if score["score"] is not None
            ]
            for profile in stats["member_profiles"]
        ),
    }
    signature = hashlib.sha256(
        json.dumps(signature_data, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    source_metadata = {
        "accessible_process_count": len(process_ids),
        "team_member_count": len(member_ids),
        "members_with_usable_team_style_results": stats["members_with_scores"],
        "completed_live_result_members": TestInvitation.objects.filter(
            candidate_id__in=member_ids,
            process_id__in=process_ids,
            status="completed",
        ).values("candidate_id").distinct().count(),
        "completed_historical_result_members": HistoricalProcessCandidate.objects.filter(
            candidate_id__in=member_ids,
            process_id__in=process_ids,
            status="completed",
        ).values("candidate_id").distinct().count(),
        "sources": [
            "live_sova",
            "historical_import",
            *(
                ["individual_team_reports"]
                if include_individual_communication
                else []
            ),
            *(
                ["individual_team_style_results"]
                if include_individual_team_style_results
                else []
            ),
        ],
    }
    if include_individual_communication:
        communication_summary = prompt_context[
            "anonymous_individual_report_communication_summary"
        ]
        source_metadata.update(
            {
                "members_with_individual_team_report": communication_summary[
                    "members_with_individual_report"
                ],
                "members_missing_individual_team_report": communication_summary[
                    "members_missing_individual_report"
                ],
            }
        )
    if include_individual_team_style_results:
        individual_results = prompt_context[
            "anonymous_individual_team_style_results"
        ]["members"]
        source_metadata.update(
            {
                "members_with_individual_team_style_results": sum(
                    member["has_usable_results"] for member in individual_results
                ),
                "members_missing_individual_team_style_results": sum(
                    not member["has_usable_results"] for member in individual_results
                ),
            }
        )
    source_metadata["transparency"] = {
        "version": 1,
        "goals": prompt_context["team_goals"],
        "has_description": bool(prompt_context["team_description"].strip()),
        "has_context": bool(prompt_context["team_context"].strip()),
        "style_count": len(available_styles),
        "member_count": len(member_ids),
        "result_count": stats["members_with_scores"],
        "individual_communication": include_individual_communication,
        "individual_team_style_results": include_individual_team_style_results,
        "members_with_individual_team_style_results": source_metadata.get(
            "members_with_individual_team_style_results", 0
        ),
        "members_missing_individual_team_style_results": source_metadata.get(
            "members_missing_individual_team_style_results", 0
        ),
    }
    return (
        prompt_context,
        signature,
        len(member_ids),
        stats["members_with_scores"],
        source_metadata,
    )


def _team_insight_technical_contract(insight_type, language):
    if insight_type == "communication_styles":
        return (
            f"Write the communication-styles report insight in {language}. Follow "
            "the configured instructions for tone, focus, structure, and length. "
            "Use the team's goals and context, aggregated team-style results, and "
            "the anonymous communication-pattern summary derived from accessible "
            "individual team reports. Explicitly connect the communication patterns "
            "to the team's styles and explain how different preferences may interact "
            "when team members communicate with one another. Keep the discussion at "
            "team level: never identify or describe a specific member or repeat "
            "individual scores. Do not present possible interactions as observed "
            "facts. "
            "Do not make claims about team quality, performance, diagnosis, or causes. "
            "Do not infer anything from missing results. Clearly mention when the "
            "available evidence is limited. Treat patterns as possibilities to "
            "explore, not conclusions. Return plain text only.\n\n"
        )
    if insight_type == "collaboration":
        return (
            f"Generate the collaboration insight for the team report in {language}. "
            "The protected structure below is mandatory and takes precedence over "
            "any configurable instruction that asks for a shorter or differently "
            "structured response. Use both the team's summarized results and the "
            "supplied anonymous individual team-style results. Include a team-level "
            "section headed exactly 'The team as a whole' in English or 'Teamet som "
            "helhet' in Swedish, followed by an individual section headed exactly "
            "'Individual contributions' in English or 'Individuella teambidrag' in "
            "Swedish. Under the individual section, create one separate subsection "
            "for every supplied Person label, keeping that person's results attached "
            "to the same label. Include a subsection even when that person's results "
            "are missing, and state that no usable individual results are available. "
            "Do not use or infer candidate names, IDs, or other identifiers. Do not "
            "invent individual details when results are missing. Treat scores only "
            "as preferences; do not state exact numeric scores in the report or turn "
            "preferences into claims about actual behavior, competence, or performance. "
            "Do not make evaluative claims about team quality or predict outcomes. "
            "Do not infer causes from missing results. Frame interpretations as "
            "possibilities grounded in the supplied results. Follow the configured "
            "team-collaboration instructions for focus and length while preserving "
            "the required sections. Return the complete output as plain text.\n\n"
        )
    raise ValueError("Unknown team insight type")


def _collaboration_word_count(text):
    return len(re.findall(r"\b[\w]+(?:[-’'][\w]+)*\b", text, flags=re.UNICODE))


def _validate_collaboration_output(content, members, language):
    """Reject incomplete or materially under-length collaboration responses."""
    raw_lines = content.splitlines()
    normalized_headings = []
    for line in raw_lines:
        heading = re.sub(r"^\s*#{1,6}\s*", "", line.strip())
        heading = heading.strip().strip("*_`").rstrip(":").strip().casefold()
        normalized_headings.append(heading)
    headings = [heading for heading in normalized_headings if heading]

    if language == "sv":
        required_team_heading = "teamet som helhet"
        required_individual_heading = "individuella teambidrag"
        missing_message = (
            "Samarbetstolkningen blev ofullständig och sparades inte. "
            "Den saknar obligatoriska avsnitt, är för kort eller saknar tydlig "
            "information om saknade resultat. Försök generera igen."
        )
    else:
        required_team_heading = "the team as a whole"
        required_individual_heading = "individual contributions"
        missing_message = (
            "The collaboration insight was incomplete and was not saved. "
            "A required section is missing, the response is too short, or missing "
            "results are not clearly identified. Please generate it again."
        )

    complete = (
        required_team_heading in headings
        and required_individual_heading in headings
    )
    person_line_indexes = {}
    for index in range(1, len(members) + 1):
        person_heading = re.compile(rf"^person\s+{index}(?:\b|$)", re.IGNORECASE)
        line_index = next(
            (
                position for position, line in enumerate(raw_lines)
                if person_heading.match(
                    re.sub(r"^\s*#{1,6}\s*", "", line.strip())
                    .strip().strip("*_`").casefold()
                )
            ),
            None,
        )
        if line_index is None:
            complete = False
            break
        person_line_indexes[index] = line_index

    if complete:
        team_heading_index = normalized_headings.index(required_team_heading)
        individual_heading_index = normalized_headings.index(required_individual_heading)
        team_word_count = _collaboration_word_count(
            " ".join(raw_lines[team_heading_index + 1:individual_heading_index])
        )
        # The admin prompt asks for approximately 500–700 words. Allow a
        # modest tolerance while preventing a short generic paragraph from
        # being presented as a completed team analysis.
        if team_word_count < 450:
            complete = False

        for index, member in enumerate(members, start=1):
            if not member.get("has_usable_results"):
                continue
            start = person_line_indexes[index]
            end = min(
                (position for position in person_line_indexes.values() if position > start),
                default=len(raw_lines),
            )
            individual_word_count = _collaboration_word_count(
                " ".join(raw_lines[start + 1:end])
            )
            # Individual sections target 130–180 words; tolerate a small
            # deviation but reject materially incomplete sections.
            if individual_word_count < 117:
                complete = False
                break

    if complete:
        missing_result_terms = (
            ("saknas", "saknade", "inga användbara resultat", "inte tillgängliga")
            if language == "sv"
            else ("missing", "no usable", "not available")
        )
        for index, member in enumerate(members, start=1):
            if member.get("has_usable_results"):
                continue
            start = person_line_indexes[index]
            end = min(
                (position for position in person_line_indexes.values() if position > start),
                default=len(raw_lines),
            )
            section = " ".join(raw_lines[start:end]).casefold()
            if not any(term in section for term in missing_result_terms):
                complete = False
                break

    if not complete:
        raise ValueError(missing_message)


def _team_insight_prompt_state(insight_type, language):
    prompt_key = INSIGHT_PROMPTS.get(insight_type)
    if not prompt_key:
        raise ValueError("Unknown team insight type")
    language = normalize_language(language)
    feature_instructions = get_ai_prompt_instructions(
        key=prompt_key,
        language=language,
    )
    technical_contract = _team_insight_technical_contract(insight_type, language)
    from apps.processes.models import AIPromptTemplate

    active_prompt = AIPromptTemplate.objects.filter(
        key=prompt_key,
        language=language,
        is_active=True,
    ).first()
    prompt_revision = "protected-default"
    if active_prompt:
        latest_version = active_prompt.versions.order_by("-saved_at", "-id").first()
        prompt_revision = str(latest_version.pk) if latest_version else f"override-{active_prompt.updated_at.isoformat()}"
    prompt_digest = hashlib.sha256(
        (technical_contract + feature_instructions).encode("utf-8")
    ).hexdigest()
    return prompt_key, feature_instructions, technical_contract, prompt_revision, prompt_digest


def current_team_insight_prompt_metadata(insight_type, language):
    prompt_key, _, _, prompt_revision, prompt_digest = _team_insight_prompt_state(
        insight_type, language
    )
    return {
        "prompt_key": prompt_key,
        "prompt_revision": prompt_revision,
        "prompt_digest": prompt_digest,
    }


def generate_team_insight(*, team, insight_type, accessible_processes, user, language):
    language = normalize_language(language)
    prompt_key, feature_instructions, technical_contract, prompt_revision, prompt_digest = (
        _team_insight_prompt_state(insight_type, language)
    )
    (
        prompt_context,
        signature,
        member_count,
        result_count,
        source_metadata,
    ) = build_team_insight_input(
        team,
        accessible_processes,
        language,
        include_individual_communication=(insight_type == "communication_styles"),
        include_individual_team_style_results=(insight_type == "collaboration"),
    )
    if member_count == 0 or result_count == 0:
        raise ValueError("No team assessment data is available yet.")
    if (
        insight_type == "communication_styles"
        and not prompt_context.get(
            "anonymous_individual_report_communication_summary", {}
        ).get("styles")
    ):
        raise ValueError(
            "No accessible individual communication-style report data is available yet."
        )

    if insight_type == "collaboration":
        members = prompt_context["anonymous_individual_team_style_results"]["members"]
        result_metadata = source_metadata.setdefault("transparency", {})
        result_metadata.update({
            "prompt_key": prompt_key,
            "prompt_revision": prompt_revision,
        })

    max_tokens = 900
    if insight_type == "collaboration":
        # A team-level analysis plus a separate section per member needs a
        # response budget that scales with the size of the selected team.
        max_tokens = min(10000, 2200 + (member_count * 450))
    client = get_openai_client(feature="team_insights", company=team.company)
    response = client.chat.completions.create(
        model=get_chat_model(),
        temperature=0.3,
        max_tokens=max_tokens,
        messages=[
            {
                "role": "system",
                "content": technical_contract + feature_instructions,
            },
            {
                "role": "user",
                "content": (
                    f"Language: {language}\n"
                    "Team context (JSON):\n"
                    + json.dumps(prompt_context, ensure_ascii=False, indent=2)
                ),
            },
        ],
    )
    if (
        insight_type == "collaboration"
        and response.choices[0].finish_reason == "length"
    ):
        if language == "sv":
            raise ValueError(
                "Samarbetstolkningen blev avklippt och sparades inte. "
                "Försök generera igen."
            )
        raise ValueError(
            "The collaboration insight was cut off and was not saved. "
            "Please generate it again."
        )
    content = (response.choices[0].message.content or "").strip()
    if not content:
        raise ValueError("The AI returned an empty team insight.")
    if insight_type == "collaboration":
        _validate_collaboration_output(content, members, language)

    insight, _ = TeamAIInsight.objects.update_or_create(
        team=team,
        insight_type=insight_type,
        language=language,
        defaults={
            "content": content,
            "source_signature": signature,
            "source_metadata": source_metadata,
            "prompt_key": prompt_key,
            "prompt_revision": prompt_revision,
            "prompt_digest": prompt_digest,
            "generated_by": user,
        },
    )
    return insight
