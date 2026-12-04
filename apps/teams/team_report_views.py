from __future__ import annotations

from django.contrib import messages
from apps.accounts.report_branding import get_report_branding
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _, get_language

from apps.core.integrations.integrity_guard import without_integrity_guard
from apps.processes.models import HistoricalProcessCandidate, TestInvitation
from apps.processes.services.access import get_accessible_processes_for_user
from apps.processes.services.candidate_profile import build_historical_candidate_profile
from apps.processes.services.team_styles import build_team_style_profile

from .views import (
    TEAM_STYLE_ORDER,
    TEAM_STYLE_QUADRANTS,
    _accessible_candidate_ids,
    _team_visibility_queryset,
    _user_can_edit_team,
    get_initials,
)


STYLE_KEY_BY_NAME = {
    "Connector": "connector",
    "Catalyst": "catalyst",
    "Director": "director",
    "Energiser": "energiser",
    "Architect": "architect",
    "Harmoniser": "harmoniser",
    "Analyst": "analyst",
    "Auditor": "auditor",
}

TEAM_STYLE_CHART_GROUPS = (
    ("Explore", ("Connector", "Catalyst")),
    ("Lead", ("Director", "Energiser")),
    ("Deliver", ("Architect", "Harmoniser")),
    ("Critically review", ("Analyst", "Auditor")),
)


def _as_list(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    return []


def _collect_live_competencies(invitation):
    """Collect Sova competency rows from every available live payload shape."""
    activities = []

    activities.extend(_as_list(invitation.sova_activities))

    payloads = [
        invitation.sova_payload,
        invitation.result_payload,
        invitation.project_results,
    ]

    for payload in payloads:
        if not isinstance(payload, dict):
            continue

        activities.extend(_as_list(payload.get("activities")))

        for phase in _as_list(payload.get("phases")):
            if isinstance(phase, dict):
                activities.extend(_as_list(phase.get("activities")))

        competencies = _as_list(payload.get("competencies"))
        if competencies:
            activities.append({"competencies": competencies})

    for phase in _as_list(invitation.sova_phases):
        if isinstance(phase, dict):
            activities.extend(_as_list(phase.get("activities")))

    competencies = []
    for activity in activities:
        if not isinstance(activity, dict):
            continue

        for competency in _as_list(activity.get("competencies")):
            if isinstance(competency, dict):
                competencies.append(without_integrity_guard(competency))

    return competencies


def _values_from_profile(profile):
    values = {}
    chart_styles = {
        style.get("key"): style
        for style in profile.get("chart_styles") or []
        if style.get("key")
    }

    for name, key in STYLE_KEY_BY_NAME.items():
        style = chart_styles.get(key)
        if not style or not style.get("available"):
            continue

        value = style.get("raw_value")
        if value is None:
            value = style.get("display_value")

        try:
            value = float(value)
        except (TypeError, ValueError):
            continue

        values[name] = max(1.0, min(5.0, value))

    return values


def _values_from_live_invitation(invitation):
    competencies = _collect_live_competencies(invitation)
    if not competencies:
        return {}

    return _values_from_profile(
        build_team_style_profile(competencies)
    )


def _values_from_historical_candidate(historical_candidate):
    profile = build_historical_candidate_profile(historical_candidate)
    team_style_scores = profile.get("team_style_scores") or []
    if not team_style_scores:
        return {}

    return _values_from_profile(
        build_team_style_profile(team_style_scores)
    )


def _build_team_summary_chart(values_by_style, metric):
    """Render aggregate scores with the same eight-petal chart as the profile."""
    from apps.reports.services.leadership_report import _build_leadership_chart_svg

    quadrants = []
    source_keys = []
    scores_by_key = {}
    spoken_scores = []

    for quadrant_label, styles in TEAM_STYLE_CHART_GROUPS:
        competencies = []
        for style in styles:
            key = STYLE_KEY_BY_NAME[style]
            competencies.append({"title": _(style)})
            source_keys.append(key)
            value = values_by_style.get(style)
            if value is not None:
                scores_by_key[key] = (value, value)
                spoken_scores.append(f"{_(style)}: {value} / 5")

        quadrants.append({
            "title": _(quadrant_label),
            "competencies": competencies,
        })

    metric_labels = {
        "average": _("Average"),
        "minimum": _("Minimum"),
        "maximum": _("Maximum"),
    }
    if (get_language() or "").lower().startswith("sv"):
        metric_labels.update({
            "average": "Medelvärde",
            "minimum": "Lägsta",
            "maximum": "Högsta",
        })
    content = {
        "chart_intro": {
            "title": f"{_('Team role profile chart')} · {metric_labels[metric]}",
            "body": "; ".join(spoken_scores),
        },
        "quadrants": quadrants,
    }
    return _build_leadership_chart_svg(
        content,
        scores_by_key,
        get_language(),
        source_keys=source_keys,
        svg_id_prefix=f"team-summary-{metric}",
        svg_extra_class="team-style-flower__wheel team-summary-wheel-svg",
        sova_quadrant_layout=True,
        chart_radius=289,
    )


def build_candidate_team_style_profile(candidate_id, process_ids=None):
    """
    Use the latest accessible live result, falling back to historical data.
    The returned object is built by the same service as the candidate sheet;
    no new AI content is generated for team profiles or PDF exports.
    """
    live_qs = TestInvitation.objects.filter(candidate_id=candidate_id)
    historical_qs = HistoricalProcessCandidate.objects.filter(
        candidate_id=candidate_id
    )

    if process_ids is not None:
        process_ids = list(process_ids)
        if not process_ids:
            return build_team_style_profile([])
        live_qs = live_qs.filter(process_id__in=process_ids)
        historical_qs = historical_qs.filter(process_id__in=process_ids)

    for invitation in live_qs.order_by("-completed_at", "-created_at"):
        competencies = _collect_live_competencies(invitation)
        if not competencies:
            continue
        profile = build_team_style_profile(competencies, svg_id_prefix=f"team-style-wheel-member-{candidate_id}")
        if profile["available"]:
            return profile

    for historical_candidate in historical_qs.order_by("-completed_at", "-created_at"):
        candidate_profile = build_historical_candidate_profile(historical_candidate)
        scores = candidate_profile.get("team_style_scores") or []
        if not scores:
            continue
        profile = build_team_style_profile(scores, svg_id_prefix=f"team-style-wheel-member-{candidate_id}")
        if profile["available"]:
            return profile

    return build_team_style_profile([])


def build_candidate_team_style_values(candidate_id, process_ids=None):
    """Return the same accessible STIVE values used by the candidate profile."""
    return _values_from_profile(
        build_candidate_team_style_profile(candidate_id, process_ids=process_ids)
    )


def build_team_style_statistics(team, candidate_ids=None, process_ids=None):
    memberships = (
        team.memberships
        .select_related("candidate")
        .order_by(
            "candidate__last_name",
            "candidate__first_name",
            "candidate__email",
        )
    )

    if candidate_ids is not None:
        memberships = memberships.filter(candidate_id__in=candidate_ids)

    candidates = [membership.candidate for membership in memberships]
    style_values = {style: [] for style in TEAM_STYLE_ORDER}
    member_profiles = []

    for candidate in candidates:
        candidate_profile = build_candidate_team_style_profile(
            candidate.id,
            process_ids=process_ids,
        )
        candidate_values = _values_from_profile(candidate_profile)
        member_scores = []

        for style in TEAM_STYLE_ORDER:
            value = candidate_values.get(style)

            if value is not None:
                style_values[style].append(
                    {
                        "candidate": candidate,
                        "value": float(value),
                    }
                )

            member_scores.append(
                {
                    "style": style,
                    "quadrant": TEAM_STYLE_QUADRANTS.get(style, ""),
                    "score": (
                        round(float(value), 1)
                        if value is not None
                        else None
                    ),
                    "score_rounded": (
                        round(float(value))
                        if value is not None
                        else None
                    ),
                    "percent": (
                        min(max(round((float(value) / 5) * 100, 1), 0), 100)
                        if value is not None
                        else 0
                    ),
                }
            )

        has_scores = any(item["score"] is not None for item in member_scores)

        member_profiles.append(
            {
                "candidate": candidate,
                "initials": get_initials(candidate),
                "scores": member_scores,
                "profile": candidate_profile,
                "has_scores": has_scores,
            }
        )

    # The wheel mirrors the preference concept in the individual report:
    # each person's two highest and two lowest available style results.
    # Include cutoff ties, but never put the same tied middle result in both
    # rings. No team-level extrema or artificial threshold is substituted.
    preference_wheel_by_style = {
        style: {"style": style, "most": [], "least": []}
        for style in TEAM_STYLE_ORDER
    }
    preference_wheel_member_count = 0
    for member in member_profiles:
        available = [
            (item["style"], item["score"])
            for item in member["scores"] if item["score"] is not None
        ]
        if len(available) < 4:
            continue
        values = sorted(value for _, value in available)
        lowest_cutoff = values[1]
        highest_cutoff = values[-2]
        if values[0] == values[-1]:
            continue

        candidate = member["candidate"]
        name = (
            f"{candidate.first_name} {candidate.last_name}"
        ).strip() or candidate.email
        added = False
        for style, score in available:
            attribution = {
                "name": name,
                "initials": member["initials"],
                "score": score,
            }
            if score >= highest_cutoff and score > lowest_cutoff:
                preference_wheel_by_style[style]["most"].append(attribution)
                added = True
            if score <= lowest_cutoff and score < highest_cutoff:
                preference_wheel_by_style[style]["least"].append(attribution)
                added = True
        if added:
            preference_wheel_member_count += 1

    average_rows = []
    minimum_rows = []
    maximum_rows = []
    most_least_rows = []

    for style in TEAM_STYLE_ORDER:
        values = style_values[style]
        numeric_values = [item["value"] for item in values]

        if numeric_values:
            avg_value = sum(numeric_values) / len(numeric_values)
            max_value = max(numeric_values)
            min_value = min(numeric_values)

            most_candidates = [
                {
                    "name": (
                        f"{item['candidate'].first_name} "
                        f"{item['candidate'].last_name}"
                    ).strip()
                    or item["candidate"].email,
                    "initials": get_initials(item["candidate"]),
                }
                for item in values
                if item["value"] == max_value
            ]

            least_candidates = [
                {
                    "name": (
                        f"{item['candidate'].first_name} "
                        f"{item['candidate'].last_name}"
                    ).strip()
                    or item["candidate"].email,
                    "initials": get_initials(item["candidate"]),
                }
                for item in values
                if item["value"] == min_value
            ]
        else:
            avg_value = None
            max_value = None
            min_value = None
            most_candidates = []
            least_candidates = []

        average_rows.append(
            {
                "style": style,
                "quadrant": TEAM_STYLE_QUADRANTS.get(style, ""),
                "average": (
                    round(avg_value, 1)
                    if avg_value is not None
                    else None
                ),
                "average_rounded": (
                    round(avg_value)
                    if avg_value is not None
                    else None
                ),
                "average_percent": (
                    min(max(round((avg_value / 5) * 100, 1), 0), 100)
                    if avg_value is not None
                    else 0
                ),
                "count": len(numeric_values),
            }
        )

        minimum_rows.append(
            {
                "style": style,
                "quadrant": TEAM_STYLE_QUADRANTS.get(style, ""),
                "minimum": (
                    round(min_value, 1)
                    if min_value is not None
                    else None
                ),
                "minimum_percent": (
                    min(max(round((min_value / 5) * 100, 1), 0), 100)
                    if min_value is not None
                    else 0
                ),
                "count": len(numeric_values),
            }
        )

        maximum_rows.append(
            {
                "style": style,
                "quadrant": TEAM_STYLE_QUADRANTS.get(style, ""),
                "maximum": (
                    round(max_value, 1)
                    if max_value is not None
                    else None
                ),
                "maximum_rounded": (
                    round(max_value)
                    if max_value is not None
                    else None
                ),
                "maximum_percent": (
                    min(max(round((max_value / 5) * 100, 1), 0), 100)
                    if max_value is not None
                    else 0
                ),
                "count": len(numeric_values),
            }
        )

        most_least_rows.append(
            {
                "style": style,
                "quadrant": TEAM_STYLE_QUADRANTS.get(style, ""),
                "most": most_candidates,
                "least": least_candidates,
                "max": (
                    round(max_value, 1)
                    if max_value is not None
                    else None
                ),
                "min": (
                    round(min_value, 1)
                    if min_value is not None
                    else None
                ),
            }
        )

    ranked_averages = sorted(
        average_rows,
        key=lambda item: (
            item["average"] if item["average"] is not None else -1
        ),
        reverse=True,
    )

    ranked_maximums = sorted(
        maximum_rows,
        key=lambda item: (
            item["maximum"] if item["maximum"] is not None else -1
        ),
        reverse=True,
    )

    members_with_scores = sum(
        1 for member in member_profiles if member["has_scores"]
    )

    strongest_average = (
        ranked_averages[0]
        if ranked_averages and ranked_averages[0]["average"] is not None
        else None
    )
    lowest_average = (
        ranked_averages[-1]
        if ranked_averages and ranked_averages[-1]["average"] is not None
        else None
    )

    # Keep aggregate tables in their existing order. Only the chart follows
    # the clockwise position of the individual Sova/Talena eight-style wheel.
    chart_order = [
        "Catalyst", "Director", "Energiser", "Architect",
        "Harmoniser", "Analyst", "Auditor", "Connector",
    ]
    average_by_style = {row["style"]: row["average"] for row in average_rows}
    minimum_by_style = {row["style"]: row["minimum"] for row in minimum_rows}
    maximum_by_style = {row["style"]: row["maximum"] for row in maximum_rows}
    summary_chart_svgs = {
        "average": _build_team_summary_chart(average_by_style, "average"),
        "minimum": _build_team_summary_chart(minimum_by_style, "minimum"),
        "maximum": _build_team_summary_chart(maximum_by_style, "maximum"),
    }

    return {
        "styles": TEAM_STYLE_ORDER,
        "average_rows": average_rows,
        "minimum_rows": minimum_rows,
        "maximum_rows": maximum_rows,
        "ranked_averages": ranked_averages,
        "ranked_maximums": ranked_maximums,
        "most_least_rows": most_least_rows,
        "preference_wheel_rows": [
            preference_wheel_by_style[style] for style in chart_order
        ],
        "preference_wheel_member_count": preference_wheel_member_count,
        "member_profiles": member_profiles,
        "members_total": len(candidates),
        "members_with_scores": members_with_scores,
        "strongest_average": strongest_average,
        "lowest_average": lowest_average,
        "chart_labels": chart_order,
        "chart_average_values": [
            average_by_style[style] for style in chart_order
        ],
        "chart_min_values": [
            minimum_by_style[style] for style in chart_order
        ],
        "chart_max_values": [
            maximum_by_style[style] for style in chart_order
        ],
        "summary_chart_svgs": summary_chart_svgs,
    }


@login_required
def team_detail(request, pk):
    accessible_processes, company = get_accessible_processes_for_user(
        request.user,
        include_archived=True,
    )

    team = get_object_or_404(
        _team_visibility_queryset(request.user, company),
        pk=pk,
    )

    accessible_candidate_ids = _accessible_candidate_ids(
        accessible_processes
    )

    memberships = (
        team.memberships
        .filter(candidate_id__in=accessible_candidate_ids)
        .select_related("candidate")
        .prefetch_related("candidate__team_memberships__team")
        .order_by(
            "candidate__last_name",
            "candidate__first_name",
            "candidate__email",
        )
    )

    candidate_ids = list(
        memberships.values_list("candidate_id", flat=True)
    )
    accessible_process_ids = list(
        accessible_processes.values_list("id", flat=True)
    )

    live_process_count = (
        TestInvitation.objects
        .filter(
            candidate_id__in=candidate_ids,
            process_id__in=accessible_process_ids,
        )
        .values("process_id")
        .distinct()
        .count()
    )

    completed_count = (
        TestInvitation.objects
        .filter(
            candidate_id__in=candidate_ids,
            process_id__in=accessible_process_ids,
            status="completed",
        )
        .count()
    )

    historical_count = (
        HistoricalProcessCandidate.objects
        .filter(
            candidate_id__in=candidate_ids,
            process_id__in=accessible_process_ids,
        )
        .count()
    )

    stats = {
        "members": len(candidate_ids),
        "processes": live_process_count,
        "completed": completed_count,
        "historical": historical_count,
    }

    team_style_stats = build_team_style_statistics(
        team,
        candidate_ids=accessible_candidate_ids,
        process_ids=accessible_process_ids,
    )

    from .ai_insights import (
        build_team_insight_input,
        current_team_insight_prompt_metadata,
        normalize_language,
    )
    from .models import TeamAIInsight

    language = normalize_language(get_language())
    communication_prompt_context, communication_signature, _, _, _ = build_team_insight_input(
        team, accessible_processes, language, include_individual_communication=True,
    )
    has_communication_data = bool(
        communication_prompt_context[
            "anonymous_individual_report_communication_summary"
        ]["styles"]
    )
    _, collaboration_signature, _, _, _ = build_team_insight_input(
        team,
        accessible_processes,
        language,
        include_individual_team_style_results=True,
    )
    current_prompt_metadata = {
        insight_type: current_team_insight_prompt_metadata(insight_type, language)
        for insight_type in ("communication_styles", "collaboration")
    }
    insight_rows = TeamAIInsight.objects.filter(
        team=team,
        language=language,
    )
    insights = {
        insight.insight_type: {
            "record": insight,
            "is_stale": (
                insight.source_signature
                != (
                    communication_signature
                    if insight.insight_type == "communication_styles"
                    else collaboration_signature
                )
                or insight.prompt_key
                != current_prompt_metadata.get(insight.insight_type, {}).get("prompt_key")
                or insight.prompt_revision
                != current_prompt_metadata.get(insight.insight_type, {}).get("prompt_revision")
                or insight.prompt_digest
                != current_prompt_metadata.get(insight.insight_type, {}).get("prompt_digest")
            ),
        }
        for insight in insight_rows
    }
    insight_sections = [
        {
            "type": "communication_styles",
            "title_sv": "Kommunikationsstilar",
            "title_en": "Communication styles",
            "can_generate": has_communication_data,
            "insight": insights.get("communication_styles"),
        },
        {
            "type": "collaboration",
            "title_sv": "Samarbete",
            "title_en": "Collaboration",
            "can_generate": bool(team_style_stats["members_with_scores"]),
            "insight": insights.get("collaboration"),
        },
    ]

    return render(
        request,
        "customer/teams/team_detail.html",
        {
            "company": company,
            "team": team,
            "report_branding": get_report_branding(team.company),
            "memberships": memberships,
            "stats": stats,
            "team_style_stats": team_style_stats,
            "team_insights": insights,
            "insight_sections": insight_sections,
            "insight_language": language,
            "can_edit_team": _user_can_edit_team(
                request.user,
                company,
                team,
            ),
        },
    )


@login_required
def team_communication_styles_report(request, pk):
    accessible_processes, company = get_accessible_processes_for_user(
        request.user,
        include_archived=True,
    )
    team = get_object_or_404(
        _team_visibility_queryset(request.user, company),
        pk=pk,
    )

    from .ai_insights import (
        build_team_insight_input,
        current_team_insight_prompt_metadata,
        normalize_language,
    )
    from .models import TeamAIInsight

    language = normalize_language(get_language())
    prompt_context, signature, member_count, result_count, source_metadata = (
        build_team_insight_input(
            team,
            accessible_processes,
            language,
            include_individual_communication=True,
        )
    )
    accessible_candidate_ids = _accessible_candidate_ids(accessible_processes)
    process_ids = list(accessible_processes.values_list("id", flat=True))
    team_style_stats = build_team_style_statistics(
        team,
        candidate_ids=accessible_candidate_ids,
        process_ids=process_ids,
    )
    summary = prompt_context["anonymous_individual_report_communication_summary"]
    communication_by_key = {
        row["style_key"]: row for row in summary["styles"]
    }
    communication_style_rows = []
    for aggregate in team_style_stats["average_rows"]:
        style_key = STYLE_KEY_BY_NAME.get(aggregate["style"])
        communication = communication_by_key.get(style_key, {})
        communication_style_rows.append(
            {
                "title": _(aggregate["style"]),
                "average": aggregate["average"],
                "average_percent": aggregate["average_percent"],
                "members_with_team_style_result": aggregate["count"],
                "communication_tendency": communication.get(
                    "communication_tendency", ""
                ),
                "members_with_communication_result": communication.get(
                    "members_with_style_result", 0
                ),
                "member_counts": communication.get(
                    "member_counts",
                    {"prominent": 0, "situational": 0, "less_likely": 0},
                ),
                "has_communication_data": bool(communication),
            }
        )

    current_prompt = current_team_insight_prompt_metadata(
        "communication_styles", language
    )
    insight_record = TeamAIInsight.objects.filter(
        team=team,
        insight_type="communication_styles",
        language=language,
    ).first()
    insight = None
    if insight_record:
        insight = {
            "record": insight_record,
            "is_stale": (
                insight_record.source_signature != signature
                or insight_record.prompt_key != current_prompt["prompt_key"]
                or insight_record.prompt_revision != current_prompt["prompt_revision"]
                or insight_record.prompt_digest != current_prompt["prompt_digest"]
            ),
        }

    return render(
        request,
        "customer/teams/team_communication_styles_report.html",
        {
            "company": company,
            "team": team,
            "communication_style_rows": communication_style_rows,
            "members_with_individual_report": summary[
                "members_with_individual_report"
            ],
            "members_missing_individual_report": summary[
                "members_missing_individual_report"
            ],
            "has_communication_data": bool(summary["styles"]),
            "team_member_count": member_count,
            "team_members_with_results": result_count,
            "team_source_metadata": source_metadata.get("transparency"),
            "insight": insight,
            "insight_language": language,
            "can_edit_team": _user_can_edit_team(request.user, company, team),
        },
    )


@login_required
def generate_team_insight_view(request, pk, insight_type):
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    if request.method != "POST":
        if is_ajax:
            return JsonResponse({"ok": False}, status=405)
        return redirect("teams:team_detail", pk=pk)

    accessible_processes, company = get_accessible_processes_for_user(
        request.user,
        include_archived=True,
    )
    team = get_object_or_404(
        _team_visibility_queryset(request.user, company),
        pk=pk,
    )
    if not _user_can_edit_team(request.user, company, team):
        if is_ajax:
            return JsonResponse({"ok": False}, status=403)
        return redirect("teams:team_detail", pk=team.pk)

    from .ai_insights import generate_team_insight

    try:
        insight = generate_team_insight(
            team=team,
            insight_type=insight_type,
            accessible_processes=accessible_processes,
            user=request.user,
            language=get_language(),
        )
    except ValueError as exc:
        message = _(str(exc))
        if is_ajax:
            return JsonResponse({"ok": False, "message": str(message)}, status=422)
        messages.warning(request, message)
    except Exception:
        message = _("The team insight could not be generated. Please try again later.")
        if is_ajax:
            return JsonResponse({"ok": False, "message": str(message)}, status=500)
        messages.error(request, message)
    else:
        if is_ajax:
            return JsonResponse(
                {
                    "ok": True,
                    "content": insight.content,
                    "generated_at": insight.generated_at.isoformat(),
                    "sources": (insight.source_metadata or {}).get("transparency"),
                }
            )
        messages.success(request, _("Team insight updated."))

    return redirect("teams:team_detail", pk=team.pk)
