Warning: truncated output (original token count: 99828)
Total output lines: 13200

from django.contrib.auth.decorators import login_required
from django.db.models import Max
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.http import url_has_allowed_host_and_scheme
from apps.core.integrations.sova import SovaClient
from apps.projects.models import ProjectMeta
from apps.accounts.report_branding import get_report_branding
from .forms import TestProcessCreateForm, CandidateCreateForm
from .models import (
    TestProcess,
    Candidate,
    TestInvitation,
    SelfRegistration,
    ProcessLabel,
    HistoricalProcessCandidate,
)
from .interview_question_models import InterviewQuestionNote
from .purpose_utils import normalize_purpose_key
from .ai_insight_updates import build_candidate_ai_update_state
from apps.reports.services.candidate_insights import (
    build_general_insight_input,
    generate_general_candidate_insights,
)
from apps.reports.services.leadership_report import (
    build_leadership_report_content,
)
from apps.reports.services.derailment_report import (
    build_derailment_report_content,
)


from apps.core.utils.auth import is_admin

from apps.core.ai.decision_support import (
    create_empty_pre_interview_decision_support,
    apply_pre_interview_decision_support_event,
    stream_pre_interview_decision_support,
    save_pre_interview_decision_support,

    create_empty_post_interview_decision_support,
    apply_post_interview_decision_support_event,
    stream_post_interview_decision_support,
    save_post_interview_decision_support,
)

# Talena cognitive AI language batch 1
from apps.core.ai.cognitive_interpretation import (
    extract_cognitive_results,
    create_empty_cognitive_interpretation,
    apply_cognitive_interpretation_event,
    stream_cognitive_interpretation,
    save_cognitive_interpretation,
)

from apps.core.ai.cognitive_questions import (
    create_empty_cognitive_questions,
    apply_cognitive_questions_event,
    stream_cognitive_questions,
    save_cognitive_questions,
)

from apps.core.ai.motivation_interpretation import (
    MOTIVATION_DEFINITIONS,
    extract_motivation_results,
    create_empty_motivation_interpretation,
    apply_motivation_interpretation_event,
    stream_motivation_interpretation,
    save_motivation_interpretation,
)

from apps.core.ai.motivation_questions import (
    create_empty_motivation_questions,
    apply_motivation_questions_event,
    stream_motivation_questions,
    save_motivation_questions,
)

from apps.core.ai.response_style_guidance import (
    create_empty_response_style_guidance,
    apply_response_style_guidance_event,
    stream_response_style_guidance,
    save_response_style_guidance,
    RESPONSE_STYLE_GUIDANCE_SCHEMA_VERSION,
)

from apps.processes.services.team_styles import (
    build_team_style_profile,
)

from .services.process_recommendations import (
    PROCESS_PURPOSES,
    PURPOSE_RECOMMENDED_TESTS,
    AVAILABLE_TESTS,
    build_default_process_name,
    resolve_sova_template,
    extract_tests_from_project_name,
)

from apps.core.ai.personality_interpretation import (
    create_empty_personality_interpretation,
    apply_personality_interpretation_event,
    stream_personality_interpretation,
    save_personality_interpretation,
)
from apps.core.ai.manager_report_interview_comments import visible_manager_report_comments
from apps.core.ai.manager_report_personality import (
    PERSONALITY_MANAGER_REPORT_THEMES,
    apply_manager_report_personality_event,
    empty_manager_report_personality,
    save_manager_report_personality,
    stream_manager_report_personality,
)

from apps.processes.services.candidate_insights import (
    build_candidate_insights,
)
from apps.processes.services.candidate_profile import (
    build_historical_candidate_profile,
)
from apps.processes.services.cognitive_insights import (
    build_cognitive_insight_results as _build_cognitive_insight_results,
)

from apps.processes.models import (
    HistoricalProcessCandidate,
    TestInvitation,
    TestProcess,
)

from apps.core.ai.purpose_fit import (
    purpose_supports_fit,
    build_assessment_evidence,
    create_empty_purpose_fit,
    apply_purpose_fit_event,
    generate_candidate_purpose_fit_events,
    save_candidate_purpose_fit,
)

from apps.core.ai.language import (
    ai_content_language_matches,
    get_request_ai_language,
    mark_ai_content_outdated_if_language_changed,
)

# Talena personality language batch 1

from apps.processes.services.historical_assessment_import import import_historical_assessment_file
from django.db.models import Count, Max, OuterRef, Subquery, IntegerField
from django.db.models.functions import Coalesce
from apps.processes.models import HistoricalProcessCandidate
from django.contrib import messages
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.db.utils import IntegrityError
from apps.processes.services.process_locking import can_delete_process_safely
from apps.processes.services.project_assessment_status import (
    project_test_columns,
    attach_test_statuses,
    invitation_test_statuses,
)
from .forms import SelfRegisterForm
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _, get_language

from apps.processes.interview_config import (
    get_interview_section_config,
)
from django.views.decorators.http import require_POST
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.core.mail import EmailMultiAlternatives
from apps.emails.models import EmailTemplate, EmailLog
from apps.emails.utils import render_placeholders
from django.core.mail import send_mail
from django.http import StreamingHttpResponse, JsonResponse
from apps.accounts.utils.org_access import get_accessible_orgunit_ids
from .purpose_context_config import get_purpose_context_config

from urllib.parse import urlparse
from django.http import HttpResponseRedirect
from django.db.models import Count, Q
from datetime import datetime, date, time

from django.http import HttpResponse
from apps.accounts.utils.permissions import filter_by_user_accounts, user_can_access_account
from apps.accounts.utils.org_access import get_effective_orgunit_permissions, user_can_view_process, user_can_edit_process, get_company_for_user, filter_processes_for_user
from django.http import HttpResponseForbidden

from apps.processes.services.send_tests import send_assessments_and_emails
from .purpose_context_config import get_purpose_context_config

import json
import uuid
import requests

from django.conf import settings

from apps.accounts.models import Company, CompanyMember, OrgUnit
from apps.projects.models import ProjectMeta

from apps.activity.models import ActivityEvent
from apps.activity.services import log_event, customer_visible_activity, candidate_journey_activity

from apps.reports.libraries.motivation.builder import (
    build_scores_by_competency,
    build_practitioner_report,
    build_motivation_report,
    build_motivation_coaching_report,
    build_manager_report,
    build_candidate_report
)

from apps.core.ai.candidate_summary import (
    stream_candidate_summary,
    save_candidate_summary,
)

from apps.reports.libraries.personality.resolver import build_personality_reports_for_candidate
from apps.reports.libraries.personality.profile_contrasts import (
    build_profile_contrast_analysis,
)
from apps.reports.libraries.personality.communication_guidance import (
    build_static_communication_guidance,
)
from .project_personality_trait_selection import (
    project_response_style_trait_names,
)
from apps.reports.libraries.personality.builder import (
    build_profile_from_resolved_report,
)
from apps.reports.libraries.personality.response_styles import (
    build_response_style_results as build_localized_response_style_results,
)

# Talena personality UI and response styles language batch 1

from apps.reports.libraries.cognitive.builder import build_cognitive_reports_for_test

from .forms import TestProcessWizardCreateForm

from apps.reports.libraries.purpose.content import get_report_mode_content

from apps.processes.services.process_recommendations import (
    PROCESS_PURPOSES,
    AVAILABLE_TESTS,
    PURPOSE_RECOMMENDED_TESTS,
    resolve_sova_template,
    build_default_process_name,
)

from apps.processes.services.process_recommendations import PROCESS_PURPOSES

from .models import ProcessRoleContext
from .forms import ProcessRoleContextForm

from apps.core.ai.personality_questions import (
    extract_personality_results,
    extract_personality_question_traits,
    normalise_selected_traits,
    create_empty_personality_questions,
    apply_personality_questions_event,
    stream_personality_questions,
    save_personality_questions,
    get_personality_question_count,
    personality_questions_cover_all_traits,
)

def build_cognitive_results_for_ai_owner(
    owner,
) -> list[dict]:
    """
    Build cognitive percentile evidence for either:

    - TestInvitation
    - HistoricalProcessCandidate
    """

    process = owner.process

    # ---------------------------------------------------------
    # ACTIVE CANDIDATE
    # ---------------------------------------------------------

    if not getattr(
        process,
        "is_historical",
        False,
    ):
        return extract_cognitive_results(
            owner
        )

    # ---------------------------------------------------------
    # HISTORICAL CANDIDATE
    # ---------------------------------------------------------

    profile = build_historical_candidate_profile(
        owner
    )

    ability_results = (
        profile.get("ability_results")
        or {}
    )

    labels = {
        "logical": "Logical reasoning",
        "numerical": "Numerical reasoning",
        "verbal": "Verbal reasoning",
    }

    results = []

    for key in (
        "logical",
        "numerical",
        "verbal",
    ):
        item = ability_results.get(key)

        if not item:
            continue

        percentile = item.get("percentile")

        if percentile is None:
            percentile = item.get("value")

        if percentile is None:
            continue

        try:
            percentile = int(
                round(float(percentile))
            )
        except (TypeError, ValueError):
            continue

        percentile = max(
            0,
            min(100, percentile),
        )

        results.append(
            {
                "key": key,
                "label": labels[key],
                "percentile": percentile,
            }
        )

    return results

def build_motivation_results_for_ai_owner(
    owner,
) -> list[dict]:
    """
    Build motivation evidence for either:

    - TestInvitation
    - HistoricalProcessCandidate

    Returns the same structure expected by the
    motivation AI generators.
    """

    process = owner.process

    # ---------------------------------------------------------
    # ACTIVE CANDIDATE
    # ---------------------------------------------------------

    if not getattr(
        process,
        "is_historical",
        False,
    ):
        return extract_motivation_results(
            owner
        )

    # ---------------------------------------------------------
    # HISTORICAL CANDIDATE
    # ---------------------------------------------------------

    profile = build_historical_candidate_profile(
        owner
    )

    motivation_competencies = (
        profile.get(
            "motivation_competencies"
        )
        or []
    )

    results_by_name = {}

    for item in motivation_competencies:
        name = str(
            item.get("competency")
            or item.get("name")
            or ""
        ).strip()

        if not name:
            continue

        # Preserve the exact imported STIVE value. Rounded
        # values are only a compatibility fallback.
        raw_score = item.get(
            "stive"
        )

        if raw_score is None:
            raw_score = item.get(
                "stive_rounded"
            )

        if raw_score is None:
            raw_score = item.get(
                "score"
            )

        score = normalise_five_point_score(
            raw_score
        )

        if score is None:
            continue

        name_key = name.casefold()

        results_by_name[name_key] = {
            "name": name,
            "score": score,
            "definition": (
                MOTIVATION_DEFINITIONS.get(
                    name_key,
                    "",
                )
            ),
        }

    return list(
        results_by_name.values()
    )

# Talena cognitive results language batch 1
def build_cognitive_insight_results(
    verbal_percentile=None,
    logical_percentile=None,
    numerical_percentile=None,
):
    """Keep the existing Candidate Insights API over the shared service."""
    return _build_cognitive_insight_results(
        verbal_percentile=verbal_percentile,
        logical_percentile=logical_percentile,
        numerical_percentile=numerical_percentile,
    )


def build_response_style_results(
    personality_competencies,
):
    return build_localized_response_style_results(
        personality_competencies
    )


def build_personality_results_for_ai_owner(
    owner,
) -> list[dict]:
    """
    Build personality trait evidence for either:

    - TestInvitation
    - HistoricalProcessCandidate
    """

    process = owner.process

    # ---------------------------------------------------------
    # ACTIVE CANDIDATE
    # ---------------------------------------------------------
    if not getattr(
        process,
        "is_historical",
        False,
    ):
        return extract_personality_results(
            owner
        )

    # ---------------------------------------------------------
    # HISTORICAL CANDIDATE
    # ---------------------------------------------------------
    profile = build_historical_candidate_profile(
        owner
    )

    historical_competencies = (
        profile.get(
            "personality_competencies"
        )
        or []
    )

    excluded_competencies = {
        "social desirability",
        "fillers",
        "reliability",
        "profile spread",
        "ratings spread",
    }

    results_by_name = {}

    for item in historical_competencies:
        name = str(
            item.get("competency")
            or item.get("name")
            or ""
        ).strip()

        if not name:
            continue

        name_key = name.lower()

        if name_key in excluded_competencies:
            continue

        raw_sten = item.get(
            "sten_rounded"
        )

        if raw_sten is None:
            raw_sten = item.get(
                "sten"
            )

        # Historical imports may keep the imported STEN value
        # in the generic score field.
        if raw_sten is None:
            raw_sten = item.get(
                "score"
            )

        try:
            sten = int(
                round(float(raw_sten))
            )
        except (TypeError, ValueError):
            continue

        sten = max(
            1,
            min(10, sten),
        )

        results_by_name[name_key] = {
            "name": name,
            "sten": sten,
        }

    return list(
        results_by_name.values()
    )


def build_personality_question_traits_for_ai_owner(
    owner,
) -> list[dict]:
    """
    Return the 18 parent personality traits used by
    Personality Questions for either an active or
    historical candidate.
    """

    results = build_personality_results_for_ai_owner(
        owner
    )

    allowed_trait_keys = {
        "cooperative",
        "empathy",
        "supporting",
        "connecting",
        "dynamic",
        "influential",
        "goal focused",
        "achievement striving",
        "structured",
        "analytical",
        "complex thinking",
        "creativity",
        "adaptability",
        "straightforward",
        "status avoidance",
        "modesty",
        "resilience",
        "emotional control",
        "independence",
    }

    def normalise_trait_key(value):
        text = str(
            value or ""
        ).strip().casefold()

        for character in (
            "_",
            "-",
            "–",
            "—",
            "/",
        ):
            text = text.replace(
                character,
                " ",
            )

        return " ".join(
            text.split()
        )

    return [
        result
        for result in results
        if normalise_trait_key(
            result.get("name")
        ) in allowed_trait_keys
    ]


def build_response_styles_for_guidance_owner(
    guidance_owner,
):
    """
    Build response-style results for either:

    - TestInvitation
    - HistoricalProcessCandidate

    The AI endpoint uses this helper so it does not need to build the
    entire candidate detail context before generating guidance.
    """

    process = guidance_owner.process

    # ---------------------------------------------------------
    # HISTORICAL CANDIDATE
    # ---------------------------------------------------------
    if getattr(process, "is_historical", False):
        profile = build_historical_candidate_profile(
            guidance_owner
        )

        historical_competencies = (
            profile.get("personality_competencies")
            or []
        )

        personality_competencies = []

        for item in historical_competencies:
            personality_competencies.append({
                "competency": (
                    item.get("competency")
                    or item.get("name")
                ),
                "sten": item.get("sten"),
                "sten_rounded": item.get(
                    "sten_rounded"
                ),
                "percentile": item.get("percentile"),
                "source": "historical_import",
            })

        return build_response_style_results(
            personality_competencies
        )

    # ---------------------------------------------------------
    # ACTIVE CANDIDATE
    # ---------------------------------------------------------
    payload = guidance_owner.sova_payload or {}

    activities = list(
        guidance_owner.sova_activities
        or payload.get("activities")
        or []
    )

    if not activities:
        for phase in payload.get("phases") or []:
            activities.extend(
                phase.get("activities") or []
            )

    personality_competencies = []

    for activity in activities:
        activity_name = (
            activity.get("activity")
            or ""
        ).strip().lower()

        is_personality_activity = (
            activity_name == "personality assessment"
            or activity_name == (
                "sova personality questionnaire"
            )
            or "personality" in activity_name
        )

        if not is_personality_activity:
            continue

        for competency in (
            activity.get("competencies")
            or []
        ):
            personality_competencies.append({
                "competency": competency.get(
                    "competency"
                ),
                "sten": competency.get("sten"),
                "sten_rounded": competency.get(
                    "sten_rounded"
                ),
                "percentile": competency.get(
                    "percentile"
                ),
            })

    return build_response_style_results(
        personality_competencies
    )


def build_profile_contrast_analysis_for_guidance_owner(
    guidance_owner,
    *,
    language_code="sv",
):
    """Build contrast evidence using the same canonical profile resolver."""
    process = guidance_owner.process

    if getattr(process, "is_historical", False):
        historical_profile = build_historical_candidate_profile(
            guidance_owner
        )
        source = "historical_import"
        competencies = [
            {
                "competency": item.get("competency") or item.get("name"),
                "sten": item.get("sten"),
                "sten_rounded": item.get("sten_rounded"),
            }
            for item in (historical_profile.get("personality_competencies") or [])
        ]
        activities = [{
            "activity": "Personality Assessment",
            "competencies": competencies,
        }]
    else:
        payload = guidance_owner.sova_payload or {}
        activities = list(
            guidance_owner.sova_activities
            or payload.get("activities")
            or []
        )
        if not activities:
            for phase in payload.get("phases") or []:
                activities.extend(phase.get("activities") or [])
        source = "sova_assessment"

    personality_reports = build_personality_reports_for_candidate(
        sova_activities=activities,
    )
    resolved_report = next(
        (
            report for report in personality_reports
            if report.get("report_id") == "trait_indicator_profile"
        ),
        None,
    )
    personality_profile = (
        build_profile_from_resolved_report(
            resolved_report=resolved_report,
            language=language_code,
            include_missing_traits=False,
        )
        if resolved_report
        else None
    )
    return build_profile_contrast_analysis(
        personality_profile,
        language=language_code,
        source=source,
    )


def build_motivation_insight_section(
    mq_competencies,
    candidate_name="",
):
    """
    Build the complete motivation profile used in Candidate Insights.

    Motivation results retain precise STIVE scores from 1 to 5 for ranking and display.

    The profile:
    - preserves Sova's four motivation areas
    - shows all available motivation factors
    - identifies more prominent and less central drivers
    - does not interpret low scores as weaknesses or automatic demotivators
    """
    candidate_label = (
        (candidate_name or "").strip()
        or "The candidate"
    )

    def normalise_name(value):
        text = str(value or "").strip().lower()

        replacements = {
            "_": " ",
            "-": " ",
            "–": " ",
            "/": " ",
            "&": " and ",
        }

        for old, new in replacements.items():
            text = text.replace(old, new)

        return " ".join(text.split())

    def get_score(item):
        """
        Motivation uses Sova's five-point STIVE scale.

        Do not fall back to percentile or STEN here, because those values
        must not be presented as scores out of five.
        """

        for key in (
            "stive",
            "score",
            "stive_rounded",
        ):
            value = item.get(key)

            if value is None:
                continue

            try:
                score = float(value)
            except (TypeError, ValueError):
                continue

            score = max(1.0, min(5.0, score))

            return int(score) if score.is_integer() else score

        return None
    
    factor_interpretations = {
        "attachment": {
            "summary_phrase": (
                "close working relationships and a clear sense of belonging"
            ),
            "support_phrase": (
                "regular collaboration, mutual support and trusted relationships"
            ),
            "top_text": (
                "{name} is likely to gain energy from close working relationships, "
                "collaboration and a clear sense of belonging. Regular interaction, "
                "mutual support and opportunities to build strong connections with "
                "colleagues may contribute to engagement over time."
            ),
        },

        "customer_service": {
            "summary_phrase": (
                "helping customers and understanding their needs"
            ),
            "support_phrase": (
                "regular customer contact and opportunities to provide useful service"
            ),
            "top_text": (
                "{name} is likely to be motivated by understanding customer needs "
                "and providing helpful service. They may gain energy from building "
                "strong customer relationships, solving customer problems and seeing "
                "that their work creates a positive customer experience."
            ),
        },

        "work_life_balance": {
            "summary_phrase": (
                "a sustainable balance between work and life outside work"
            ),
            "support_phrase": (
                "clear boundaries, a manageable workload and a sustainable pace"
            ),
            "top_text": (
                "{name} is likely to value a sustainable balance between work and "
                "life outside work. Clear expectations, reasonable boundaries and "
                "enough flexibility to manage personal commitments may help maintain "
                "energy and engagement over time."
            ),
        },

        "people_development": {
            "summary_phrase": (
                "helping other people learn and develop"
            ),
            "support_phrase": (
                "opportunities to coach, support and develop others"
            ),
            "top_text": (
                "{name} is likely to gain energy from helping other people grow and "
                "develop. They may enjoy coaching, sharing knowledge and providing "
                "support that enables colleagues or team members to strengthen their "
                "skills and confidence."
            ),
        },

        "stability": {
            "summary_phrase": (
                "continuity, predictability and a sense of security"
            ),
            "support_phrase": (
                "clear structures, continuity and a predictable working environment"
            ),
            "top_text": (
                "{name} is likely to be motivated by continuity, predictability and "
                "a sense of security at work. Clear structures, dependable conditions "
                "and confidence about what lies ahead may support sustained engagement."
            ),
        },

        "authority": {
            "summary_phrase": (
                "influence, responsibility and opportunities to lead"
            ),
            "support_phrase": (
                "decision-making responsibility and scope to shape direction"
            ),
            "top_text": (
                "{name} is likely to be motivated by having influence and meaningful "
                "responsibility. They may gain energy from leading others, shaping "
                "direction and being trusted to make decisions that affect outcomes."
            ),
        },

        "independence": {
            "summary_phrase": (
                "freedom to make decisions and shape how work is carried out"
            ),
            "support_phrase": (
                "trust, personal ownership and freedom from unnecessary control"
            ),
            "top_text": (
                "{name} is likely to value freedom in how work is planned and carried "
                "out. They may be most engaged when trusted to make decisions, organise "
                "their own workload and use their judgement without unnecessary control."
            ),
        },

        "recognition": {
            "summary_phrase": (
                "recognition and visible appreciation for personal contribution"
            ),
            "support_phrase": (
                "clear feedback and acknowledgement of effort and results"
            ),
            "top_text": (
                "{name} is likely to appreciate visible recognition for their work "
                "and contribution. Clear feedback, praise and acknowledgement of "
                "successful performance may reinforce motivation and engagement."
            ),
        },

        "making_a_difference": {
            "summary_phrase": (
                "creating a meaningful and positive impact"
            ),
            "support_phrase": (
                "a clear purpose and visible connection between work and wider impact"
            ),
            "top_text": (
                "{name} is likely to be motivated by seeing that their work contributes "
                "to something meaningful. They may gain energy from roles where the "
                "purpose is clear and where their contribution creates a visible "
                "positive impact for others or the wider organisation."
            ),
        },

        "acquisition": {
            "summary_phrase": (
                "financial reward and tangible outcomes"
            ),
            "support_phrase": (
                "clear rewards and a visible connection between contribution and gain"
            ),
            "top_text": (
                "{name} is likely to be motivated by tangible rewards and financial "
                "outcomes. They may respond positively when strong contribution is "
                "connected to clear benefits, incentives or opportunities for material gain."
            ),
        },

        "achievement": {
            "summary_phrase": (
                "challenging goals, visible progress and achievement"
            ),
            "support_phrase": (
                "clear targets, stretching objectives and visible measures of success"
            ),
            "top_text": (
                "{name} is likely to gain energy from clear and challenging goals. "
                "They may enjoy overcoming difficulties, measuring progress and seeing "
                "that sustained effort has led to a meaningful achievement."
            ),
        },

        "quality": {
            "summary_phrase": (
                "producing accurate and high-quality work"
            ),
            "support_phrase": (
                "high standards and enough time to deliver reliable results"
            ),
            "top_text": (
                "{name} is likely to be motivated by producing work of a consistently "
                "high standard. They may take pride in accuracy, reliability and "
                "ensuring that the final result meets both expectations and agreed commitments."
            ),
        },

        "learning": {
            "summary_phrase": (
                "learning, development and building new capability"
            ),
            "support_phrase": (
                "regular opportunities to develop knowledge and learn new skills"
            ),
            "top_text": (
                "{name} is likely to gain energy from learning and developing new "
                "capabilities. Opportunities to expand their knowledge, practise new "
                "skills and continue progressing may be important for longer-term engagement."
            ),
        },

        "ethics": {
            "summary_phrase": (
                "clear ethical principles and alignment with personal values"
            ),
            "support_phrase": (
                "transparent decisions and organisational standards that align with their values"
            ),
            "top_text": (
                "{name} is likely to place considerable importance on ethical standards "
                "and personal principles. They may be most engaged in environments where "
                "decisions are transparent and organisational practices align with what "
                "they consider fair and responsible."
            ),
        },

        "commercial_focus": {
            "summary_phrase": (
                "commercial impact and measurable business value"
            ),
            "support_phrase": (
                "visible business outcomes and a clear connection between work and commercial results"
            ),
            "top_text": (
                "{name} is likely to be motivated by creating visible commercial value. "
                "They may gain energy from understanding how their work contributes to "
                "revenue, growth or other measurable business outcomes."
            ),
        },

        "curiosity": {
            "summary_phrase": (
                "exploring new information and unfamiliar questions"
            ),
            "support_phrase": (
                "opportunities to investigate, discover and solve unfamiliar problems"
            ),
            "top_text": (
                "{name} is likely to gain energy from exploring new information and "
                "understanding unfamiliar topics. They may enjoy investigating questions, "
                "discovering new perspectives and solving problems that stimulate their interest."
            ),
        },

        "creativity": {
            "summary_phrase": (
                "generating ideas and finding original solutions"
            ),
            "support_phrase": (
                "room to experiment, challenge established approaches and develop new ideas"
            ),
            "top_text": (
                "{name} is likely to be motivated by opportunities to generate ideas "
                "and find original solutions. They may gain energy from experimentation, "
                "creative problem-solving and work that allows established approaches "
                "to be reconsidered."
            ),
        },

        "enjoyment": {
            "summary_phrase": (
                "an enjoyable and positive working atmosphere"
            ),
            "support_phrase": (
                "positive relationships, humour and an engaging day-to-day environment"
            ),
            "top_text": (
                "{name} is likely to value an enjoyable and positive atmosphere at work. "
                "They may gain energy from friendly relationships, humour and a working "
                "environment where day-to-day activities feel engaging and personally satisfying."
            ),
        },

        "variety": {
            "summary_phrase": (
                "variety, change and different types of work"
            ),
            "support_phrase": (
                "a changing mix of tasks, challenges and ways of working"
            ),
            "top_text": (
                "{name} is likely to be motivated by variety and change in their work. "
                "They may gain energy from moving between different tasks, encountering "
                "new challenges and using a broad range of skills rather than following "
                "the same routine for long periods."
            ),
        },

        "risk": {
            "summary_phrase": (
                "challenge, uncertainty and calculated risk"
            ),
            "support_phrase": (
                "room to make considered decisions when outcomes are not fully known"
            ),
            "top_text": (
                "{name} is likely to be motivated by situations where the outcome is "
                "not fully known and where calculated risk is part of the work. They "
                "may be comfortable making decisions without complete certainty and "
                "may gain energy from roles that offer challenge, pace and the opportunity "
                "to see whether a bold course of action pays off."
            ),
        },
    }

    motivation_model = [
        {
            "key": "belonging",
            "title": "Belonging",
            "subtitle": (
                "Social connection, support and a sense of belonging at work"
            ),
            "icon_class": "fa-solid fa-people-group",
            "factors": [
                {
                    "key": "attachment",
                    "name": "Affiliation",
                    "aliases": [
                        "attachment",
                        "affiliation",
                    ],
                    "description": (
                        "Value social interaction with others at work. This is a primary driver for them. Enjoys the feeling of belonging to a team and is driven by developing strong bonds and good working relationships."
                    ),
                },
                {
                    "key": "customer_service",
                    "name": "Customer Service",
                    "aliases": [
                        "customer service",
                        "customer focus",
                    ],
                    "description": (
                        "Thrives in a customer-oriented role where they get to help and support others. Values building relationships with customers and understanding customer needs. Places great emphasis on meeting and exceeding customer needs and expectations."
                    ),
                },
                {
                    "key": "work_life_balance",
                    "name": "Work-life Balance",
                    "aliases": [
                        "work life balance",
                        "work-life balance",
                    ],
                    "description": (
                        "Values work-life balance so they can fulfil their commitments both at work and outside. Looks for clear boundaries so they can switch off at the end of the workday and devote that time to other activities that are important."
                    ),
                },
                {
                    "key": "people_development",
                    "name": "People Development",
                    "aliases": [
                        "people development",
                        "developing people",
                    ],
                    "description": (
                        "Helps and supports others and actively contributes to their development. Enjoys guiding others through difficult times and helping others overcome adversity or challenges. Offers proactive support so others can grow."
                    ),
                },
                {
                    "key": "stability",
                    "name": "Stability",
                    "aliases": [
                        "stability",
                        "security",
                    ],
                    "description": (
                        "Wants to feel secure at work and will probably prefer to work in an industry or organisation they see as stable. Places importance on feeling that their position at work is secure and is likely to be more concerned with having stability in their role."
                    ),
                },
            ],
        },
        {
            "key": "influence",
            "title": "Impact",
            "subtitle": (
                "Autonomy, recognition and opportunities to shape outcomes"
            ),
            "icon_class": "fa-solid fa-hand-pointer",
            "factors": [
                {
                    "key": "authority",
                    "name": "Authority",
                    "aliases": [
                        "authority",
                    ],
                    "description": (
                        "Values the opportunity to take on leadership positions and the opportunity for promotion. Appreciates roles where there is room to set direction, organise others and ensure work is done properly."
                    ),
                },
                {
                    "key": "independence",
                    "name": "Autonomy",
                    "aliases": [
                        "independence",
                        "autonomy",
                        "self determination",
                        "self direction",
                    ],
                    "description": (
                        "Values the freedom to make their own decisions about how to plan their time and organise their work. Performs at their best when trusted to set their own work direction and complete their work in the way they see fit."
                    ),
                },
                {
                    "key": "recognition",
                    "name": "Recognition",
                    "aliases": [
                        "recognition",
                    ],
                    "description": (
                        "Is motivated by recognition, praise and appreciation. Prioritises activities or projects that are visible in the organisation so others can see the work they do and the value they add. Positive feedback and praise are motivating for them."
                    ),
                },
                {
                    "key": "making_a_difference",
                    "name": "Making a difference",
                    "aliases": [
                        "making a difference",
                        "make a difference",
                        "purpose",
                    ],
                    "description": (
                        "Wants to feel that they make a positive difference to others. Considers it important to be part of an organisation whose goals and purpose seem worthwhile to them, and to be able to see how their work has a beneficial impact on society at large."
                    ),
                },
                {
                    "key": "acquisition",
                    "name": "Acquisition",
                    "aliases": [
                        "acquisition",
                        "reward",
                        "financial reward",
                    ],
                    "description": (
                        "Is motivated by financial reward and by working in a well-paid role so they can afford the things they want without having to worry about costs. The focus on salary and benefits is strong; attractive remuneration is motivating."
                    ),
                },
            ],
        },
        {
            "key": "growth",
            "title": "Growth",
            "subtitle": (
                "Achievement, quality, development and meaningful standards"
            ),
            "icon_class": "fa-solid fa-arrow-trend-up",
            "factors": [
                {
                    "key": "achievement",
                    "name": "Achievement",
                    "aliases": [
                        "achievement",
                        "performance",
                    ],
                    "description": (
                        "Is energised by defined and challenging goals to work towards. Professionally challenging opportunities are important; thrives on competition and an environment where they have the opportunity to compare their performance to others."
                    ),
                },
                {
                    "key": "quality",
                    "name": "Quality",
                    "aliases": [
                        "quality",
                    ],
                    "description": (
                        "Is motivated by delivering high-quality results on a consistent basis. Takes pride in producing work that is in line with both what they have promised and what is expected of them. Ensures their work is completed as perfectly as possible."
                    ),
                },
                {
                    "key": "learning",
                    "name": "Learning",
                    "aliases": [
                        "learning",
                        "development",
                    ],
                    "description": (
                        "Is driven by the opportunity to learn and develop their expertise. Feels comfortable in an environment where there are plenty of opportunities for ongoing training and development to master new skills."
                    ),
                },
                {
                    "key": "ethics",
                    "name": "Ethics",
                    "aliases": [
                        "ethics",
                        "ethical standards",
                    ],
                    "description": (
                        "Maintains high ethical standards for themselves and the organisation they work for. Adheres to industry guidelines and best-practice requirements. Takes pride in their professional integrity and enjoys working in an organisation whose ethical values are in line with their own."
                    ),
                },
                {
                    "key": "commercial_focus",
                    "name": "Commercial Value",
                    "aliases": [
                        "commercial focus",
                        "commercial value",
                        "commercially focused",
                    ],
                    "description": (
                        "Thrives in a commercially focused role and contributes to the organisation's financial success. Values seeing the connection between their role and the organisation's results. Gains energy from seeing how their work leads to commercial profit."
                    ),
                },
            ],
        },
        {
            "key": "interest",
            "title": "Interest",
            "subtitle": (
                "Exploration, creativity, enjoyment, variety and risk"
            ),
            "icon_class": "fa-solid fa-lightbulb",
            "factors": [
                {
                    "key": "curiosity",
                    "name": "Curiosity",
                    "aliases": [
                        "curiosity",
                    ],
                    "description": (
                        "Explores and discovers new things. Pursues knowledge and experience, takes advantage of opportunities for new experiences and new information, and explores the things that capture their interest."
                    ),
                },
                {
                    "key": "creativity",
                    "name": "Creativity",
                    "aliases": [
                        "creativity",
                    ],
                    "description": (
                        "Enjoys exercising creativity, thinking outside the box, generating new ideas and identifying new solutions. Ideas and suggestions are likely to be useful, not just original for the sake of being different or unique."
                    ),
                },
                {
                    "key": "enjoyment",
                    "name": "Enjoyment",
                    "aliases": [
                        "enjoyment",
                        "joy",
                        "fun",
                    ],
                    "description": (
                        "Values an environment where they enjoy their work but can also have fun with their colleagues. Thrives in an easy-going environment where they can express their playful side, share humour with colleagues and be accepted for who they are."
                    ),
                },
                {
                    "key": "variety",
                    "name": "Variety",
                    "aliases": [
                        "variety",
                        "variation",
                    ],
                    "description": (
                        "Is motivated by a role that offers a lot of variety and the opportunity to work with many different things. Thrives in a diverse role with a mix of tasks and projects where they can focus their attention on different work demands and take advantage of their different skills."
                    ),
                },
                {
                    "key": "risk",
                    "name": "Risk",
                    "aliases": [
                        "risk",
                        "risk taking",
                    ],
                    "description": (
                        "Is motivated by risk at work and by having to face situations where the outcome is unclear. Is comfortable making risky decisions and thrives in roles that allow room to experience the thrill of taking a risk and then seeing if it pays off."
                    ),
                },
            ],
        },
    ]

    source_lookup = {}

    for item in mq_competencies or []:   
        competency_name = normalise_name(
            item.get("competency")
        )

        if competency_name:
            source_lookup[competency_name] = item

    def find_source(factor):
        for alias in factor.get("aliases", []):
            source = source_lookup.get(
                normalise_name(alias)
            )

            if source:
                return source

        return None

    def get_band(score):
        if score is None:
            return {
                "key": "missing",
                "label": "Not available",
            }

        if score <= 2:
            return {
                "key": "lower",
                "label": "Lower",
            }

        if score == 3:
            return {
                "key": "mid",
                "label": "Mid-range",
            }

        return {
            "key": "higher",
            "label": "Higher",
        }

    def build_segments(score):
        return [
            {
                "number": number,
                "filled": (
                    score is not None
                    and number <= score
                ),
            }
            for number in range(1, 6)
        ]

    used_source_ids = set()
    domains = []
    all_items = []
    item_order = 0

    for domain_index, domain_config in enumerate(motivation_model):
        domain_items = []

        for factor in domain_config["factors"]:
            source = find_source(factor)
            score = get_score(source) if source else None
            band = get_band(score)

            interpretation_config = factor_interpretations.get(
                factor["key"],
                {},
            )

            if source:
                used_source_ids.add(id(source))

            item = {
                "key": factor["key"],
                "name": factor["name"],
                "description": factor["description"],
                "domain": domain_config["title"],
                "domain_data": domain_config,
                "domain_index": domain_index,
                "score": score,
                "available": score is not None,
                "segments": build_segments(score),
                "band_key": band["key"],
                "band_label": band["label"],
                "percentile": (
                    source.get("percentile")
                    if source
                    else None
                ),
                "source_name": (
                    source.get("competency")
                    if source
                    else None
                ),
                "order": item_order,
                "summary_phrase": interpretation_config.get(
                    "summary_phrase",
                    factor["name"].lower(),
                ),

                "support_phrase": interpretation_config.get(
                    "support_phrase",
                    factor["description"].lower(),
                ),

                "top_interpretation": (
                    interpretation_config.get("top_text", "").format(
                        name=candidate_label,
                    )
                    if interpretation_config.get("top_text")
                    else (
                        f"{candidate_label} appears to be particularly motivated "
                        f"by this aspect of the working environment."
                    )
                ),
            }

            item_order += 1
            domain_items.append(item)
            all_items.append(item)

        domain_items = sorted(
            domain_items,
            key=lambda item: (
                item["score"] is None,
                -(item["score"] or 0),
                item["order"],
            ),
        )

        domains.append({
            "key": domain_config["key"],
            "title": domain_config["title"],
            "subtitle": domain_config["subtitle"],
            "icon_class": domain_config["icon_class"],
            "items": domain_items,
        })


    available_items = [
        item
        for item in all_items
        if item["available"]
    ]

    if not available_items:
        return None

    sorted_desc = sorted(
        available_items,
        key=lambda item: (
            -item["score"],
            item["order"],
        ),
    )

    sorted_asc = sorted(
        available_items,
        key=lambda item: (
            item["score"],
            item["order"],
        ),
    )

    highest_score = max(
        item["score"]
        for item in available_items
    )

    lowest_score = min(
        item["score"]
        for item in available_items
    )

    has_profile_difference = (
        highest_score != lowest_score
    )

    if has_profile_difference:
        motivators = sorted_desc[:3]
        less_central_drivers = sorted_asc[:3]
    else:
        motivators = []
        less_central_drivers = []

    # The rose and the written summaries must highlight the SAME precise
    # STIVE-ranked factors, including stable ties. Fewer than six measured
    # factors cannot form two disjoint groups of three.
    has_rose_highlights = has_profile_difference and len(available_items) >= 6
    if has_rose_highlights:
        for item in motivators:
            item["rose_highlight"] = "top"
        for item in less_central_drivers:
            item["rose_highlight"] = "bottom"

    def join_text(values):
        values = [
            value
            for value in values
            if value
        ]

        if not values:
            return ""

        if len(values) == 1:
            return values[0]

        if len(values) == 2:
            return " and ".join(values)

        return (
            f"{', '.join(values[:-1])} and {values[-1]}"
        )

    def join_names(items):
        names = [
            item["name"]
            for item in items
        ]

        if not names:
            return ""

        if len(names) == 1:
            return names[0]

        if len(names) == 2:
            return " and ".join(names)

        return (
            f"{', '.join(names[:-1])} and {names[-1]}"
        )

    for item in motivators:
        item["interpretation"] = item.get(
            "top_interpretation"
        ) or (
            f"{candidate_label} appears to be particularly motivated "
            f"by {item.get('name', 'this aspect of work').lower()}."
        )

    for item in less_central_drivers:
        item["interpretation"] = (
            f"{item['description']} This appears to be a less central "
            f"source of energy for the candidate."
        )

    if motivators:
        motivational_themes = join_text([
            item["summary_phrase"]
            for item in motivators
        ])

        supportive_conditions = join_text([
            item["support_phrase"]
            for item in motivators
        ])

        summary = (
            f"{candidate_label} is likely to be energised by "
            f"{motivational_themes}. A working environment that offers "
            f"{supportive_conditions} may therefore support sustained "
            f"engagement."
        )
    else:
        summary = (
            f"{candidate_label}'s motivation profile is relatively even, "
            f"with no clear separation between more prominent and less "
            f"central motivational drivers."
        )

    return {
        "title": "Motivation profile",
        "summary": summary,
        "domains": domains,
        # Flat chart data avoids relying on nested template dictionary lookup.
        # These items retain the same precise scores used for ranking.
        "chart_items": available_items,
        "motivators": motivators,
        "less_central_drivers": less_central_drivers,

        # Temporary compatibility with the previous template/data structure.
        "demotivators": less_central_drivers,

        "available_count": len(available_items),
        "highest_score": highest_score,
        "lowest_score": lowest_score,
        "has_profile_difference": has_profile_difference,
        "has_rose_highlights": has_rose_highlights,
    }


def build_sova_reports_for_ui(reports):
    """
    Prepare all reports received from the Sova webhook for the UI.

    Every report with a valid URL is included.
    Known report codes receive cleaner display names.
    Unknown reports fall back to the title supplied by Sova.
    """

    title_map = {
        # Cognitive candidate reports
        "TQ_CANDIDATE_LOGICAL_REASONING": (
            "Logical Reasoning – Candidate Report"
        ),
        "TQ_CANDIDATE_NUMERICAL_REASONING": (
            "Numerical Reasoning – Candidate Report"
        ),
        "TQ_CANDIDATE_VERBAL_REASONING": (
            "Verbal Reasoning – Candidate Report"
        ),

        # Cognitive practitioner reports
        "TQ_PRACTITIONER_LOGICAL_REASONING": (
            "Logical Reasoning – Practitioner Report"
        ),
        "TQ_PRACTITIONER_NUMERICAL_REASONING": (
            "Numerical Reasoning – Practitioner Report"
        ),
        "TQ_PRACTITIONER_VERBAL_REASONING": (
            "Verbal Reasoning – Practitioner Report"
        ),

        # Personality reports
        "TQ_SOVA_PQ_CANDIDATE_TRAIT": (
            "Personality Trait Report – Candidate"
        ),
        "SOVA_PQ_Team_TQ_Nordics": (
            "Team Profile"
        ),
        "TQ_PQ38_Recruitment_Report": (
            "Competency Report and Interview Guide"
        ),
        "TQ_Sova_PQ_Career_report": (
            "Career Report"
        ),
        "TQ_Sova_PQ_Derailment": (
            "Derailment Report"
        ),
        "SOVA_PQ_FULL_TRAIT_PROFILE_TQ_Nordics": (
            "Full Personality Trait Profile"
        ),
        "TQ_Sova_PQ_Leadership": (
            "Leadership Report"
        ),
        "Sova_PQ_Leadership_Manager_TQ_Nordics_Only": (
            "Leadership Report – Manager Version"
        ),
        "TQ_Sova_PQ_Potential_DNA": (
            "Potential DNA Report"
        ),
        "TQ_PQ_Practitioner_Sales_Report": (
            "Sales Profile – Practitioner Report"
        ),
        "TQ_SOVA_PQ_SUBTRAIT_REPORT": (
            "Trait and Indicator Profile"
        ),
        "TQ_PQ_Team_Composite": (
            "Team Composite Report"
        ),
    }

    def get_category(code, title):
        text = f"{code} {title}".lower()

        if "logical" in text:
            return "Logical reasoning"

        if "numerical" in text:
            return "Numerical reasoning"

        if "verbal" in text:
            return "Verbal reasoning"

        if any(word in text for word in (
            "personality",
            "pq",
            "trait",
            "leadership",
            "career",
            "derailment",
            "potential",
            "sales",
            "team",
        )):
            return "Personality"

        if "motivation" in text or "mq" in text:
            return "Motivation"

        return "Assessment report"

    result = []

    for report in reports or []:
        if not isinstance(report, dict):
            continue

        url = (report.get("url") or "").strip()

        if not url or not _is_safe_external_url(url):
            continue

        code = (report.get("code") or "").strip()
        original_title = (report.get("title") or "").strip()

        display_title = (
            title_map.get(code)
            or original_title
            or code
            or "Assessment report"
        )

        is_candidate_report = bool(
            report.get("is_candidate_report")
        )

        result.append({
            "code": code,
            "url": url,
            "title": display_title,
            "original_title": original_title,
            "category": get_category(
                code=code,
                title=original_title,
            ),
            "audience": (
                "Candidate report"
                if is_candidate_report
                else "Practitioner report"
            ),
            "is_candidate_report": is_candidate_report,
        })

    # Candidate reports first, then practitioner reports.
    return sorted(
        result,
        key=lambda item: (
            not item["is_candidate_report"],
            item["category"].lower(),
            item["title"].lower(),
        ),
    )


def _normalise_combined_question(
    item,
) -> dict | None:
    """
    Convert questions from different AI modules into one shared shape.
    """

    if isinstance(item, str):
        question = item.strip()

        if not question:
            return None

        return {
            "question": question,
            "why": "",
            "listen_for": "",
            "traits": [],
        }

    if not isinstance(item, dict):
        return None

    question = str(
        item.get("question")
        or ""
    ).strip()

    if not question:
        return None

    why = str(
        item.get("why")
        or ""
    ).strip()

    listen_for = str(
        item.get("listen_for")
        or ""
    ).strip()

    raw_traits = item.get("traits")
    traits = []

    if isinstance(raw_traits, list):
        traits = [
            str(trait).strip()
            for trait in raw_traits
            if str(trait).strip()
        ]

    return {
        "question": question,
        "why": why,
        "listen_for": listen_for,
        "traits": traits,
    }


# Talena combined questions i18n batch 1
def build_combined_candidate_questions(
    invitation,
) -> dict:
    """
    Collect saved questions from Personality, Motivation and Cognitive.

    No additional AI generation happens here.

    The cognitive source supports both:
    - the new separate cognitive questions field
    - the older cognitive interpretation field as a fallback
    """

    question_sources = [
        {
            "key": "personality",
            "title": _("Personality questions"),
            "description": _(
                "Explore how relevant personality preferences "
                "appear in practical situations."
            ),
            "result_sources": [
                {
                    "result_field": "ai_personality_questions",
                    "status_field": (
                        "ai_personality_questions_status"
                    ),
                },
            ],
        },
        {
            "key": "motivation",
            "title": _("Motivation questions"),
            "description": _(
                "Explore what may create energy, engagement "
                "and sustainable motivation."
            ),
            "result_sources": [
                {
                    # New separate Motivation Questions result.
                    "result_field": (
                        "ai_motivation_questions"
                    ),
                    "status_field": (
                        "ai_motivation_questions_status"
                    ),
                },
                {
                    # Backwards-compatible fallback for older results.
                    "result_field": (
                        "ai_motivation_interpretation"
                    ),
                    "status_field": (
                        "ai_motivation_interpretation_status"
                    ),
                },
            ],
        },
        {
            "key": "cognitive",
            "title": _("Cognitive questions"),
            "description": _(
                "Explore how the cognitive assessment results "
                "relate to practical demands and working methods."
            ),
            "result_sources": [
                {
                    # New separate Cognitive Questions result.
                    "result_field": (
                        "ai_cognitive_questions"
                    ),
                    "status_field": (
                        "ai_cognitive_questions_status"
                    ),
                },
                {
                    # Backwards-compatible fallback for older results.
                    "result_field": (
                        "ai_cognitive_interpretation"
                    ),
                    "status_field": (
                        "ai_cognitive_interpretation_status"
                    ),
                },
            ],
        },
    ]

    # #191: central interview order, counts and time estimates.
    for source in question_sources:
        interview_meta = get_interview_section_config(
            source["key"]
        )

        source["interview_order"] = (
            interview_meta["order"]
        )
        source["target_question_count"] = (
            interview_meta["question_count"]
        )
        source["estimated_minutes"] = (
            interview_meta["estimated_minutes"]
        )

    question_sources.sort(
        key=lambda source: source["interview_order"]
    )

    sections = []
    total_count = 0

    for source in question_sources:
        raw_questions = []
        status = "not_started"

        # Try each configured result source in order.
        # The first source containing questions wins.
        for result_source in source["result_sources"]:
            saved_result = (
                getattr(
                    invitation,
                    result_source["result_field"],
                    {},
                )
                or {}
            )

            possible_questions = (
                saved_result.get("questions")
                or []
            )

            if not isinstance(possible_questions, list):
                continue

            if not possible_questions:
                continue

            raw_questions = possible_questions

            status = (
                getattr(
                    invitation,
                    result_source["status_field"],
                    "not_started",
                )
                or "not_started"
            )

            break

        questions = []

        for raw_index, raw_question in enumerate(raw_questions):
            question = (
                _normalise_combined_question(
                    raw_question
                )
            )

            if question:
                question['refresh_index'] = raw_index
                question['can_refresh'] = result_source['result_field'] == f"ai_{source['key']}_questions" and status == 'completed'
                questions.append(question)

        if not questions:
            continue

        sections.append({
            "key": source["key"],
            "title": source["title"],
            "description": source["description"],
            "status": status,
            "is_outdated": status == "outdated",
            "questions": questions,
            "question_count": len(questions),
            "target_question_count": (
                source["target_question_count"]
            ),
            "estimated_minutes": (
                source["estimated_minutes"]
            ),
            "interview_order": (
                source["interview_order"]
            ),
        })

        total_count += len(questions)

    return {
        "sections": sections,
        "total_count": total_count,
        "has_questions": total_count > 0,
    }


def _normalise_final_output_list(
    value,
    *,
    limit=3,
) -> list[str]:
    """
    Return a clean and limited list of displayable strings.
    """

    if not isinstance(value, list):
        return []

    items = []

    for item in value:
        text = str(
            item
            or ""
        ).strip()

        if not text:
            continue

        items.append(text)

        if len(items) >= limit:
            break

    return items


def build_candidate_final_output(
    invitation,
    *,
    combined_questions=None,
) -> dict:
    """
    Assemble the candidate's existing saved AI content into one
    purpose-based final output.

    This function does not make any new AI request.
    """

    process = invitation.process

    overview_result = (
        invitation.ai_purpose_fit
        or {}
    )

    personality_result = (
        invitation.ai_personality_interpretation
        or {}
    )

    motivation_result = (
        invitation.ai_motivation_interpretation
        or {}
    )

    cognitive_result = (
        invitation.ai_cognitive_interpretation
        or {}
    )

    if combined_questions is None:
        combined_questions = (
            build_combined_candidate_questions(
                invitation
            )
        )

    # ---------------------------------------------------------
    # Purpose label
    # ---------------------------------------------------------

    if hasattr(
        process,
        "get_purpose_display",
    ):
        purpose_label = (
            process.get_purpose_display()
            or ""
        ).strip()
    else:
        purpose_label = ""

    if not purpose_label:
        purpose_label = (
            str(
                process.purpose
                or ""
            )
            .replace("_", " ")
            .strip()
            .title()
        )

    if not purpose_label:
        purpose_label = "General insights"

    # ---------------------------------------------------------
    # AI Overview
    # ---------------------------------------------------------

    overview_summary = str(
        overview_result.get("summary")
        or ""
    ).strip()

    overview_supporting = (
        _normalise_final_output_list(
            overview_result.get(
                "key_alignment"
            ),
            limit=3,
        )
    )

    overview_explore = (
        _normalise_final_output_list(
            overview_result.get(
                "areas_to_verify"
            ),
            limit=3,
        )
    )

    suggested_next_step = str(
        overview_result.get(
            "suggested_next_step"
        )
        or ""
    ).strip()

    overview_context_note = str(
        overview_result.get(
            "context_note"
        )
        or ""
    ).strip()

    has_overview = bool(
        overview_summary
        or overview_supporting
        or overview_explore
        or suggested_next_step
    )

    overview_status = (
        invitation.ai_purpose_fit_status
        or "not_started"
    )

    # ---------------------------------------------------------
    # Assessment-specific interpretations
    # ---------------------------------------------------------

    assessment_config = [
        {
            "key": "personality",
            "title": "Personality",
            "description": (
                "Likely behavioural preferences and "
                "how they may appear in practice."
            ),
            "result": personality_result,
            "status": (
                invitation
                .ai_personality_interpretation_status
                or "not_started"
            ),
            "summary_key": "interpretation",
            "support_key": (
                "supportive_patterns"
            ),
            "explore_key": (
                "areas_to_explore"
            ),
        },
        {
            "key": "motivation",
            "title": "Motivation",
            "description": (
                "Possible sources of engagement, energy "
                "and expectation setting."
            ),
            "result": motivation_result,
            "status": (
                invitation
                .ai_motivation_interpretation_status
                or "not_started"
            ),
            "summary_key": "interpretation",
            "support_key": (
                "engagement_conditions"
            ),
            "explore_key": (
                "areas_to_clarify"
            ),
        },
        {
            "key": "cognitive",
            "title": "Cognitive",
            "description": (
                "Indications from the available "
                "reasoning assessments."
            ),
            "result": cognitive_result,
            "status": (
                invitation
                .ai_cognitive_interpretation_status
                or "not_started"
            ),
            "summary_key": "interpretation",
            "support_key": None,
            "explore_key": "considerations",
        },
    ]

    assessment_sections = []

    for config in assessment_config:
        result = config["result"]

        summary = str(
            result.get(
                config["summary_key"]
            )
            or ""
        ).strip()

        support_items = []

        if config["support_key"]:
            support_items = (
                _normalise_final_output_list(
                    result.get(
                        config["support_key"]
                    ),
                    limit=3,
                )
            )

        explore_items = (
            _normalise_final_output_list(
                result.get(
                    config["explore_key"]
                ),
                limit=3,
            )
            if config["explore_key"]
            else []
        )

        if not (
            summary
            or support_items
            or explore_items
        ):
            continue

        status = (
            config["status"]
            or "not_started"
        )

        assessment_sections.append({
            "key": config["key"],
            "title": config["title"],
            "description": (
                config["description"]
            ),
            "summary": summary,
            "support_items": support_items,
            "explore_items": explore_items,
            "status": status,
            "is_outdated": (
                status == "outdated"
            ),
        })

    # ---------------------------------------------------------
    # Status and availability
    # ---------------------------------------------------------

    source_statuses = [
        section["status"]
        for section in assessment_sections
    ]

    if has_overview:
        source_statuses.append(
            overview_status
        )

    has_outdated_content = any(
        status == "outdated"
        for status in source_statuses
    )

    has_questions = bool(
        combined_questions.get(
            "has_questions"
        )
    )

    question_count = int(
        combined_questions.get(
            "total_count"
        )
        or 0
    )

    has_content = bool(
        has_overview
        or assessment_sections
        or has_questions
    )

    return {
        "purpose_label": purpose_label,

        "overview": {
            "summary": overview_summary,
            "supporting": overview_supporting,
            "explore": overview_explore,
            "suggested_next_step": (
                suggested_next_step
            ),
            "context_note": (
                overview_context_note
            ),
            "status": overview_status,
            "is_outdated": (
                overview_status == "outdated"
            ),
            "has_content": has_overview,
        },

        "assessment_sections": (
            assessment_sections
        ),

        "combined_questions": (
            combined_questions
        ),

        "question_count": question_count,
        "has_questions": has_questions,

        "source_count": (
            len(assessment_sections)
            + (1 if has_overview else 0)
        ),

        "has_outdated_content": (
            has_outdated_content
        ),

        "has_content": has_content,
    }

def _post_interview_evidence_changed(owner, process) -> bool:
    """Show the report warning only when saved interview content differs."""
    from .post_interview_evidence import post_interview_evidence_changed

    return post_interview_evidence_changed(owner, process)



def build_candidate_detail_context(
    process,
    invitation,
    language="sv",
):
    candidate = invitation.candidate
    candidate_report_language = getattr(
        process,
        "candidate_language",
        "sv",
    ) or "sv"
    payload = invitation.sova_payload or {}

    raw_sova_payload_json = json.dumps(
        payload,
        indent=2,
        ensure_ascii=False,
        default=str,
    )

    activities = invitation.sova_activities or payload.get("activities") or []

    if not activities:
        for phase in payload.get("phases") or []:
            activities.extend(phase.get("activities") or [])

    raw_sova_activities_json = json.dumps(
        activities,
        indent=2,
        ensure_ascii=False,
        default=str,
    )        

    def get_assessment_key(name):
        """
        Converts both ProjectMeta test names and Sova activity names
        into the same internal key, so we can avoid duplicates.
        """
        text = (name or "").strip().lower()

        if "personality" in text or text in {"pq", "personlighet"}:
            return "personality"

        if "motivation" in text or text in {"mq", "motivation questionnaire"}:
            return "motivation"

        if "numerical" in text or "numeric" in text or "numerisk" in text:
            return "numerical"

        if "logical" in text or "logisk" in text:
            return "logical"

        if "verbal" in text:
            return "verbal"

        if "one-question" in text or "one question" in text:
            return "one_question"

        return text


    def get_base_status_for_missing_activity(invitation):
        """
        Status for assessments that are part of the Sova project,
        but do not yet exist in invitation.sova_activities.
        """
        status = (invitation.status or "").strip().lower()

        if status == "completed":
            return "completed"

        if status == "started":
            return "not_started"

        if status == "sent":
            return "sent"

        if status == "created":
            return "created"

        return status or "created"


    def get_display_status(raw_status):
        status = (raw_status or "").strip().lower()

        if status in {
            "completed",
            "complete",
            "finished",
            "done",
            "result available",
            "result_available",
        }:
            return "completed"

        if status in {
            "started",
            "in progress",
            "in_progress",
        }:
            return "started"

        if status in {
            "sent",
            "invited",
        }:
            return "sent"

        if status in {
            "created",
            "not_sent",
            "not sent",
        }:
            return "created"

        if status in {
            "added",
            "not_started",
            "not started",
        }:
            return "not_started"

        # Sova can return pass/fail for small scored assessments.
        return status or "created"


    def build_sent_assessments(process, invitation, activities):
        """
        Shows the actual assessments included in the Sova project.

        Base source:
        - ProjectMeta.tests, based on process.account_code + process.project_code

        Status source:
        - invitation.sova_activities, when available

        Matching:
        - Uses internal assessment keys instead of exact display names.
        """

        meta = ProjectMeta.objects.filter(
            provider="sova",
            account_code=process.account_code,
            project_code=process.project_code,
        ).first()

        tests_raw = (getattr(meta, "tests", "") or "").strip() if meta else ""

        project_tests = [
            test_name.strip()
            for test_name in tests_raw.split(",")
            if test_name.strip()
        ]

        activity_by_key = {}

        for item in activities:
            activity_name = item.get("activity") or ""
            activity_key = get_assessment_key(activity_name)

            if activity_key:
                activity_by_key[activity_key] = item

        base_status = get_base_status_for_missing_activity(invitation)
        sent_assessments = []
        used_keys = set()

        # 1. Start with the actual tests in ProjectMeta.
        for test_name in project_tests:
            test_key = get_assessment_key(test_name)
            matching_activity = activity_by_key.get(test_key)

            if matching_activity:
                display_name = matching_activity.get("activity") or test_name
                status = get_display_status(matching_activity.get("status"))
                source = "sova_activity"
            else:
                display_name = test_name
                status = base_status
                source = "project_meta"

            sent_assessments.append({
                "activity": display_name,
                "status": status,
                "source": source,
                "key": test_key,
            })

            used_keys.add(test_key)

        # 2. Safety net: add Sova activities only if their key was not already shown.
        for item in activities:
            activity_name = item.get("activity") or ""
            activity_key = get_assessment_key(activity_name)

            if activity_key and activity_key not in used_keys:
                sent_assessments.append({
                    "activity": activity_name,
                    "status": get_display_status(item.get("status")),
                    "source": "sova_activity_extra",
                    "key": activity_key,
                })

                used_keys.add(activity_key)

        return sent_assessments


    sent_assessments = build_sent_assessments(
        process=process,
        invitation=invitation,
        activities=activities,
    )

    assessment_keys_in_process = sorted({
        assessment.get("key")
        for assessment in sent_assessments
        if assessment.get("key")
    })
    has_personality_assessment_in_process = (
        "personality" in assessment_keys_in_process
    )
    has_motivation_assessment_in_process = (
        "motivation" in assessment_keys_in_process
    )
    has_cognitive_assessments_in_process = any(
        key in assessment_keys_in_process
        for key in ("verbal", "logical", "numerical")
    )

    # The candidate card follows the candidate's journey. Internal report
    # exports and admin actions remain in the full audit log, not this tab.
    # Filter BEFORE the 50-event limit so repeated PDFs cannot hide tests.
    activity_events = list(
        candidate_journey_activity(
            ActivityEvent.objects.filter(
                company=process.company,
                process=process,
                candidate=candidate,
            )
        )
        .select_related("actor", "candidate", "invitation")
        .order_by("-created_at", "-pk")[:50]
    )

    from apps.emails.models import EmailLog

    email_log_ids = [
        (event.meta or {}).get("email_log_id")
        for event in activity_events
        if (event.meta or {}).get("email_log_id")
    ]

    email_logs_by_id = {
        log.id: log
        for log in EmailLog.objects.filter(id__in=email_log_ids)
    }

    for event in activity_events:
        email_log_id = (event.meta or {}).get("email_log_id")
        event.email_log = email_logs_by_id.get(email_log_id)

    def has_real_result(competencies):
        return any(
            comp.get("score") is not None
            or comp.get("stive") is not None
            or comp.get("stive_rounded") is not None
            or comp.get("sten") is not None
            or comp.get("sten_rounded") is not None
            or comp.get("percentile") is not None
            for comp in competencies
        )

    activity_count = len(sent_assessments)

    completed_statuses = {
        "completed",
        "complete",
        "finished",
        "done",
        "result available",
        "result_available",
    }

    tests_completed_count = sum(
        1
        for activity in activities
        if (activity.get("status") or "").strip().lower() in completed_statuses
    )

    has_any_completed_assessment = tests_completed_count > 0

    all_assessments_completed = (
        activity_count > 0
        and tests_completed_count >= activity_count
    )

    mq_competencies = []
    personality_competencies = []
    has_motivation_results = False
    has_personality_results = False

    for item in activities:
        activity_name = (item.get("activity") or "").strip().lower()
        competencies = item.get("competencies", []) or []

        is_motivation_activity = (
            activity_name == "motivation questionnaire"
            or activity_name == "sova motivation questionnaire"
            or "motivation" in activity_name
        )

        if is_motivation_activity:
            if has_real_result(competencies):
                has_motivation_results = True

            for comp in competencies:
                mq_competencies.append({
                    "competency": comp.get("competency"),
                    # Keep the precise STIVE value as the canonical score.
                    "score": (
                        comp.get("stive")
                        if comp.get("stive") is not None
                        else comp.get("stive_rounded")
                    ),
                    "stive_rounded": comp.get("stive_rounded"),
                    "stive": comp.get("stive"),
                    "sten_rounded": comp.get("sten_rounded"),
                    "sten": comp.get("sten"),
                    "percentile": comp.get("percentile"),
                })

        is_personality_activity = (
            activity_name == "personality assessment"
            or activity_name == "sova personality questionnaire"
            or "personality" in activity_name
        )

        if is_personality_activity:
            if has_real_result(competencies):
                has_personality_results = True

            for comp in competencies:
                personality_competencies.append({
                    "competency": comp.get("competency"),

                    # Team styles use Sova's five-point STIVE scale.
                    "stive": comp.get("stive"),
                    "stive_rounded": comp.get("stive_rounded"),

                    # Ordinary personality traits and response styles use STEN.
                    "sten": comp.get("sten"),
                    "sten_rounded": comp.get("sten_rounded"),

                    "percentile": comp.get("percentile"),
                })

    personality_competencies = sorted(
        personality_competencies,
        key=lambda x: (x.get("competency") or "").lower()
    )

    response_styles = build_response_style_results(
        personality_competencies
    )   

    team_style_profile = build_team_style_profile(
        personality_competencies
    )

    motivation_scores = build_scores_by_competency(mq_competencies)

    motivation_insights = build_motivation_insight_section(
        mq_competencies,
        candidate_name=candidate.first_name,
    )

    practitioner_report = build_practitioner_report(
        competencies=mq_competencies,
    )

    manager_report = build_manager_report(
        competencies=mq_competencies,
    )

    candidate_report = build_candidate_report(
        competencies=mq_competencies,
        language_code=candidate_report_language,
    )

    coaching_report = build_motivation_coaching_report(
        competencies=mq_competencies,
    )

    personality_traits_for_selection = (
        extract_personality_question_traits(
            invitation
        )
    )

    motivation_reports_for_ui = [
        practitioner_report,
        manager_report,
        coaching_report,
        candidate_report,
    ]

    def safe_motivation_score(item):
        return item.get("score") if item.get("score") is not None else -1

    def safe_personality_score(item):
        return item.get("sten_rounded") if item.get("sten_rounded") is not None else -1

    valid_mq_competencies = [
        comp for comp in mq_competencies
        if comp.get("score") is not None
    ]

    valid_personality_competencies = [
        comp for comp in personality_competencies
        if comp.get("sten_rounded") is not None
    ]

    sorted_mq_desc = sorted(
        valid_mq_competencies,
        key=safe_motivation_score,
        reverse=True,
    )

    sorted_personality_desc = sorted(
        valid_personality_competencies,
        key=safe_personality_score,
        reverse=True,
    )

    top_motivations = sorted_mq_desc[:3]
    top_personality_traits = sorted_personality_desc[:3]

    sorted_mq_asc = sorted(
        valid_mq_competencies,
        key=safe_motivation_score,
    )

    sorted_personality_asc = sorted(
        valid_personality_competencies,
        key=safe_personality_score,
    )

    motivation_development_areas = sorted_mq_asc[:2]
    personality_development_areas = sorted_personality_asc[:2]

    numerical_percentile = None
    logical_percentile = None
    verbal_percentile = None

    has_verbal_results = False
    has_logical_results = False
    has_numerical_results = False

    for item in activities:
        activity_name = item.get("activity", "")
        activity_key = get_assessment_key(activity_name)

        competencies = item.get("competencies", []) or []
        first_comp = competencies[0] if competencies else {}

        percentile = first_comp.get("percentile")

        if activity_key == "numerical":
            numerical_percentile = percentile
            has_numerical_results = percentile is not None

        elif activity_key == "logical":
            logical_percentile = percentile
            has_logical_results = percentile is not None

        elif activity_key == "verbal":
            verbal_percentile = percentile
            has_verbal_results = percentile is not None

    has_ability_results = (
        has_verbal_results
        or has_logical_results
        or has_numerical_results
    )

    general_insight_input = build_general_insight_input(
        personality_competencies=personality_competencies,
        motivation_competencies=mq_competencies,
        verbal_percentile=verbal_percentile,
        logical_percentile=logical_percentile,
        numerical_percentile=numerical_percentile,
    )

    print("=== GENERAL INSIGHT INPUT ===")
    print(json.dumps(
        general_insight_input,
        indent=2,
        ensure_ascii=False,
        default=str,
    ))
    print("=== /GENERAL INSIGHT INPUT ===")

    ability_reports_for_ui = {
        "overview": [],
        "verbal": build_cognitive_reports_for_test(
            test_key="verbal",
            percentile=verbal_percentile,
            language_code=candidate_report_language,
        ) if verbal_percentile is not None else None,

        "logical": build_cognitive_reports_for_test(
            test_key="logical",
            percentile=logical_percentile,
            language_code=candidate_report_language,
        ) if logical_percentile is not None else None,

        "numerical": build_cognitive_reports_for_test(
            test_key="numerical",
            percentile=numerical_percentile,
            language_code=candidate_report_language,
        ) if numerical_percentile is not None else None,
    }

    if ability_reports_for_ui["verbal"]:
        ability_reports_for_ui["overview"].append({
            "key": "verbal",
            "label": "Verbal",
            "percentile": verbal_percentile,
        })

    if ability_reports_for_ui["logical"]:
        ability_reports_for_ui["overview"].append({
            "key": "logical",
            "label": "Logical",
            "percentile": logical_percentile,
        })

    if ability_reports_for_ui["numerical"]:
        ability_reports_for_ui["overview"].append({
            "key": "numerical",
            "label": "Numerical",
            "percentile": numerical_percentile,
        })

    project_results = invitation.project_results or {}
    reports = invitation.sova_reports or payload.get("reports") or []

    sova_reports_for_ui = build_sova_reports_for_ui(
        reports
    )

    project_scores = (
        project_results.get("project_scores", [])
        if isinstance(project_results, dict)
        else []
    )

    competency_scores = (
        project_results.get("competency_scores", [])
        if isinstance(project_results, dict)
        else []
    )

    overall_score = (
        project_results.get("overall_score")
        if isinstance(project_results, dict)
        and project_results.get("overall_score") is not None
        else invitation.overall_score
    )

    combined_questions = (
        build_combined_candidate_questions(
            invitation
        )
    )

    final_output = (
        build_candidate_final_output(
            invitation,
            combined_questions=combined_questions,
        )
    )

    ability_results = []
    motivation_results = []
    all_competencies = []

    for item in activities:
        activity_name = item.get("activity", "") or ""
        item_status = item.get("status", "") or ""
        item_score = item.get("score")
        item_competencies = item.get("competencies", []) or []

        for comp in item_competencies:
            all_competencies.append({
                "activity": activity_name,
                "status": item_status,
                "competency": comp.get("competency"),
                "stive": comp.get("stive"),
                "stive_rounded": comp.get("stive_rounded"),
                "sten": comp.get("sten"),
                "sten_rounded": comp.get("sten_rounded"),
                "percentile": comp.get("percentile"),
                "assessment_centre": comp.get("assessment_centre"),
            })

        if activity_name in {
            "Sova Logical Reasoning Assessment",
            "Sova Numerical Reasoning Assessment",
            "Sova Verbal Reasoning Assessment",
        }:
            first_comp = item_competencies[0] if item_competencies else {}

            label_map = {
                "Sova Logical Reasoning Assessment": "Logical",
                "Sova Numerical Reasoning Assessment": "Numerical",
                "Sova Verbal Reasoning Assessment": "Verbal",
            }

            ability_results.append({
                "activity": activity_name,
                "label": label_map.get(activity_name, activity_name),
                "status": item_status,
                "score": item_score,
                "competency": first_comp.get("competency"),
                "stive": first_comp.get("stive"),
                "stive_rounded": first_comp.get("stive_rounded"),
                "sten": first_comp.get("sten"),
                "sten_rounded": first_comp.get("sten_rounded"),
                "percentile": first_comp.get("percentile"),
            })

        elif activity_name == "Motivation Questionnaire":
            for comp in item_competencies:
                motivation_results.append({
                    "activity": activity_name,
                    "competency": comp.get("competency"),
                    "stive": comp.get("stive"),
                    "stive_rounded": comp.get("stive_rounded"),
                    "sten": comp.get("sten"),
                    "sten_rounded": comp.get("sten_rounded"),
                    "percentile": comp.get("percentile"),
                    "assessment_centre": comp.get("assessment_centre"),
                })

    ability_order = {"Verbal": 1, "Logical": 2, "Numerical": 3}
    ability_results.sort(key=lambda x: ability_order.get(x["label"], 99))

    motivation_results.sort(
        key=lambda x: (x.get("competency") or "").lower()
    )

    library_status_lookup = {
        "cooperative": "not_started",
        "sensitivity": "not_started",
        "teamwork": "not_started",
        "agreeableness": "not_started",
        "empathy": "not_started",
        "tolerance": "not_started",
        "listening": "not_started",
        "warmth": "not_started",
        "supporting": "not_started",
        "developing_others": "not_started",
        "helpfulness": "not_started",
        "considerate": "not_started",
        "connecting": "not_started",
        "open_communication": "not_started",
        "building_networks": "not_started",
        "initiating_contact": "not_started",
        "dynamic": "not_started",
        "energetic": "not_started",
        "enthusiastic": "not_started",
        "risk_appetite": "not_started",
        "influential": "not_started",
        "persuading": "not_started",
        "desire_to_lead": "not_started",
        "assertive": "not_started",
        "goal_focused": "not_started",
        "competitive": "not_started",
        "challenge": "not_started",
        "self_discipline": "not_started",
        "structured": "not_started",
        "planning_and_organising": "not_started",
        "attention_to_detail": "not_started",
        "keeping_promises": "not_started",
        "analytical": "not_started",
        "data_focus": "not_started",
        "evaluating": "not_started",
        "analysing_problems": "not_started",
        "complex_thinking": "not_started",
        "strategic_thinking": "not_started",
        "conceptual": "not_started",
        "curiosity": "not_started",
        "creativity": "not_started",
        "innovating": "not_started",
        "generating_ideas": "not_started",
        "experimenting": "not_started",
        "adaptability": "not_started",
        "adapting_to_change": "not_started",
        "flexible": "not_started",
        "variety": "not_started",
        "straightforward": "not_started",
        "adhering_to_rules": "not_started",
        "candid": "not_started",
        "earnest": "not_started",
        "status_avoidance": "not_started",
        "egalitarian": "not_started",
        "collective": "not_started",
        "avoiding_status": "not_started",
        "modesty": "not_started",
        "humble": "not_started",
        "modest": "not_started",
        "avoiding_attention": "not_started",
        "resilience": "not_started",
        "tough_minded": "not_started",
        "recovering": "not_started",
        "optimistic": "not_started",
        "emotional_control": "not_started",
        "controlling_stress": "not_started",
        "calm": "not_started",
        "composed": "not_started",
        "independence": "not_started",
        "self_reliant": "not_started",
        "self_contained": "not_started",
        "thinking_independently": "not_started",
    }

    personality_reports = build_personality_reports_for_candidate(
        sova_activities=activities,
        library_status_lookup=library_status_lookup,
    )

    personality_reports = build_personality_reports_for_candidate(
        sova_activities=activities,
        library_status_lookup=library_status_lookup,
    )

    personality_profile_report = next(
        (
            report
            for report in personality_reports
            if report.get("report_id") == "trait_indicator_profile"
        ),
        None,
    )

    personality_profile = (
        build_profile_from_resolved_report(
            resolved_report=personality_profile_report,
            language=language,
            include_missing_traits=False,…49828 tokens truncated…"
            ),

            "competency": (
                item.get("competency")
                or item.get("name")
            ),

            # Five-point result used by Motivation UI.
            "score": five_point_score,
            "stive": five_point_score,
            "stive_rounded": (
                int(round(float(five_point_score)))
                if five_point_score is not None
                else None
            ),
            "scale": item.get("scale"),

            # Preserve the original imported STEN evidence.
            "sten": raw_sten,
            "sten_rounded": raw_sten_rounded,

            "percentile": item.get(
                "percentile"
            ),

            "assessment_centre": None,
            "source": "historical_import",
        }

        motivation_results.append(
            normalised_item.copy()
        )

        mq_competencies.append(
            normalised_item.copy()
        )

    normalised_personality_competencies = []

    for item in personality_competencies:
        normalised_personality_competencies.append({
            "competency": item.get("competency") or item.get("name"),
            "score": item.get("score"),
            "sten": item.get("sten"),
            "sten_rounded": item.get("sten_rounded"),
            "percentile": item.get("percentile"),
            "category": item.get("category"),
            "source": "historical_import",
        })

    normalised_team_style_scores = []

    for item in team_style_scores:
        raw_score = item.get(
            "score"
        )

        five_point_score = (
            get_historical_five_point_score(
                item
            )
        )

        raw_sten = item.get(
            "sten"
        )

        if raw_sten is None:
            raw_sten = raw_score

        raw_sten_rounded = item.get(
            "sten_rounded"
        )

        if (
            raw_sten_rounded is None
            and raw_sten is not None
        ):
            raw_sten_rounded = int(
                round(float(raw_sten))
            )

        normalised_team_style_scores.append({
            "competency": (
                item.get("competency")
                or item.get("name")
            ),

            # Five-point result used by Team styles.
            "score": five_point_score,
            "stive": five_point_score,
            "stive_rounded": five_point_score,
            "scale": item.get("scale"),

            # Preserve original imported STEN.
            "sten": raw_sten,
            "sten_rounded": raw_sten_rounded,

            "percentile": item.get(
                "percentile"
            ),

            "category": "team_style",
            "source": "historical_import",
        })

    motivation_results = sorted(
        motivation_results,
        key=lambda item: (
            item.get("competency") or ""
        ).lower(),
    )

    mq_competencies = sorted(
        mq_competencies,
        key=lambda item: (
            item.get("competency") or ""
        ).lower(),
    )

    normalised_personality_competencies = sorted(
        normalised_personality_competencies,
        key=lambda item: (
            item.get("competency") or ""
        ).lower(),
    )

    response_styles = build_response_style_results(
        normalised_personality_competencies
    )

    normalised_team_style_scores = sorted(
        normalised_team_style_scores,
        key=lambda item: (
            item.get("competency") or ""
        ).lower(),
    )

    team_style_profile = (
        build_team_style_profile(
            normalised_team_style_scores
        )
    )

    # -------------------------------------------------------------------------
    # Shared score helpers
    # -------------------------------------------------------------------------

    def safe_score(item):
        """
        Return the first available numeric value.

        Explicit None checks are used so a legitimate value of 0 is not lost.
        """
        for key in (
            "score",
            "sten_rounded",
            "stive_rounded",
            "percentile",
        ):
            value = item.get(key)

            if value is not None:
                return value

        return -1

    top_motivations = sorted(
        mq_competencies,
        key=safe_score,
        reverse=True,
    )[:3]

    combined_personality_scores = (
        normalised_personality_competencies
        + normalised_team_style_scores
    )

    top_personality_traits = sorted(
        combined_personality_scores,
        key=safe_score,
        reverse=True,
    )[:3]

    motivation_development_areas = sorted(
        mq_competencies,
        key=safe_score,
    )[:2]

    personality_development_areas = sorted(
        combined_personality_scores,
        key=safe_score,
    )[:2]

    # -------------------------------------------------------------------------
    # Data supplied to the general insight engine
    # -------------------------------------------------------------------------

    general_insight_input = build_general_insight_input(
        personality_competencies=normalised_personality_competencies,
        motivation_competencies=mq_competencies,
        verbal_percentile=verbal_percentile,
        logical_percentile=logical_percentile,
        numerical_percentile=numerical_percentile,
    )

    # Temporary development logging.
    # Remove these prints once imported profiles have been verified.
    print("=== HISTORICAL GENERAL INSIGHT INPUT ===")
    print(json.dumps(
        general_insight_input,
        indent=2,
        ensure_ascii=False,
        default=str,
    ))
    print("=== /HISTORICAL GENERAL INSIGHT INPUT ===")

    # -------------------------------------------------------------------------
    # Ability reports
    # -------------------------------------------------------------------------

    ability_reports_for_ui = {
        "overview": [],
        "verbal": (
            build_cognitive_reports_for_test(
                test_key="verbal",
                percentile=verbal_percentile,
                language_code=candidate_report_language,
            )
            if verbal_percentile is not None
            else None
        ),
        "logical": (
            build_cognitive_reports_for_test(
                test_key="logical",
                percentile=logical_percentile,
                language_code=candidate_report_language,
            )
            if logical_percentile is not None
            else None
        ),
        "numerical": (
            build_cognitive_reports_for_test(
                test_key="numerical",
                percentile=numerical_percentile,
                language_code=candidate_report_language,
            )
            if numerical_percentile is not None
            else None
        ),
    }

    if ability_reports_for_ui["verbal"]:
        ability_reports_for_ui["overview"].append({
            "key": "verbal",
            "label": "Verbal",
            "percentile": verbal_percentile,
        })

    if ability_reports_for_ui["logical"]:
        ability_reports_for_ui["overview"].append({
            "key": "logical",
            "label": "Logical",
            "percentile": logical_percentile,
        })

    if ability_reports_for_ui["numerical"]:
        ability_reports_for_ui["overview"].append({
            "key": "numerical",
            "label": "Numerical",
            "percentile": numerical_percentile,
        })

    # -------------------------------------------------------------------------
    # Motivation reports
    # -------------------------------------------------------------------------

    motivation_scores = build_scores_by_competency(
        mq_competencies
    )

    motivation_insights = build_motivation_insight_section(
        mq_competencies,
        candidate_name=candidate.first_name,
    )

    motivation_reports_for_ui = []

    if has_motivation_results:
        motivation_reports_for_ui = [
            build_practitioner_report(
                competencies=mq_competencies,
            ),
            build_manager_report(
                competencies=mq_competencies,
            ),
            build_motivation_coaching_report(
                competencies=mq_competencies,
            ),
            build_candidate_report(
                competencies=mq_competencies,
                language_code=candidate_report_language,
            ),
        ]


    # -------------------------------------------------------------------------
    # Personality reports and profile
    # -------------------------------------------------------------------------

    personality_reports = []
    personality_profile = None

    if has_personality_results:
        historical_personality_competencies = (
            normalised_personality_competencies
            + normalised_team_style_scores
        )

        historical_personality_activities = [
            {
                "activity": "Personality Assessment",
                "status": "completed",
                "competencies": (
                    historical_personality_competencies
                ),
            }
        ]

        personality_reports = (
            build_personality_reports_for_candidate(
                sova_activities=(
                    historical_personality_activities
                ),
            )
        )

        personality_profile_report = next(
            (
                report
                for report in personality_reports
                if report.get("report_id")
                == "trait_indicator_profile"
            ),
            None,
        )

        if personality_profile_report:
            personality_profile = (
                build_profile_from_resolved_report(
                    resolved_report=(
                        personality_profile_report
                    ),
                    language=language,
                    include_missing_traits=False,
                )
            )

    available_reports_count = 0

    if has_verbal_results:
        available_reports_count += 2

    if has_logical_results:
        available_reports_count += 2

    if has_numerical_results:
        available_reports_count += 2

    if has_motivation_results:
        available_reports_count += len(
            motivation_reports_for_ui
        )

    if has_personality_results:
        available_reports_count += len(
            personality_reports
        )

    # -------------------------------------------------------------------------
    # General candidate insights
    #
    # This is the temporary deterministic fallback. Later, replace this block
    # with the exact same insight generator used by active general-mode profiles.
    # -------------------------------------------------------------------------

    candidate_insights = {
        "summary": None,
        "key_strengths": [],
        "areas_to_explore": [],
        "questions": [],
        "fit": None,
        "cognitive_results": build_cognitive_insight_results(
            verbal_percentile=verbal_percentile,
            logical_percentile=logical_percentile,
            numerical_percentile=numerical_percentile,
        ),
    }
    has_completed_cognitive_results = any(
        result.get("completed")
        and result.get("key") in assessment_keys_in_process
        for result in candidate_insights["cognitive_results"]
    )

    if has_any_results:
        candidate_insights["summary"] = {
            "body": (
                "This candidate profile is based on structured historical "
                "SOVA assessment data. The insights are presented in general "
                "mode because no original process purpose or role context is "
                "available."
            )
        }

    for item in top_personality_traits[:2]:
        competency = item.get("competency")
        value = safe_score(item)

        candidate_insights["key_strengths"].append({
            "title": competency,
            "body": (
                "This is one of the candidate's higher imported personality "
                "or team style scores."
            ),
            "how_it_may_show": (
                "This may appear as a recurring behavioural preference in "
                "relevant work situations."
            ),
            "why_it_matters": (
                "This theme may be useful when considering the candidate's "
                "general work style and contribution."
            ),
            "evidence": [
                f"{competency}: {value}"
            ],
        })

    for item in top_motivations[:2]:
        competency = item.get("competency")
        value = safe_score(item)

        candidate_insights["key_strengths"].append({
            "title": competency,
            "body": (
                "This is one of the candidate's higher imported motivation "
                "scores."
            ),
            "how_it_may_show": (
                "This may indicate the conditions or activities that tend "
                "to energise and engage the candidate."
            ),
            "why_it_matters": (
                "Motivational drivers can affect engagement, satisfaction "
                "and longer-term retention."
            ),
            "evidence": [
                f"{competency}: {value}"
            ],
        })

    for item in personality_development_areas[:2]:
        competency = item.get("competency")
        value = safe_score(item)

        candidate_insights["areas_to_explore"].append({
            "title": competency,
            "body": (
                "This is one of the candidate's lower imported personality "
                "or team style scores."
            ),
            "explore_through": (
                "Ask for examples of situations where this behaviour is more "
                "or less natural for the candidate."
            ),
            "what_to_listen_for": (
                "Listen for context, self-awareness and strategies the "
                "candidate uses to adapt."
            ),
            "evidence": [
                f"{competency}: {value}"
            ],
        })

    for item in motivation_development_areas[:2]:
        competency = item.get("competency")
        value = safe_score(item)

        candidate_insights["areas_to_explore"].append({
            "title": competency,
            "body": (
                "This is one of the candidate's lower imported motivation "
                "scores."
            ),
            "explore_through": (
                "Ask which types of work situations tend to reduce energy, "
                "interest or engagement."
            ),
            "what_to_listen_for": (
                "Listen for what the candidate needs from the role, manager "
                "and working environment."
            ),
            "evidence": [
                f"{competency}: {value}"
            ],
        })

    if has_any_results:
        candidate_insights["questions"] = [
            {
                "category": "strengths",
                "category_label": "Strength",
                "question": (
                    "Which parts of your work tend to bring out your "
                    "strongest qualities?"
                ),
                "why": (
                    "This helps validate whether the imported assessment "
                    "profile matches the candidate's own experience."
                ),
                "listen_for": (
                    "Concrete examples and consistency with the strongest "
                    "assessment themes."
                ),
            },
            {
                "category": "explore",
                "category_label": "Explore",
                "question": (
                    "Are there situations where your usual working style "
                    "becomes less effective?"
                ),
                "why": (
                    "This helps add context to lower or less preferred scores "
                    "without treating them automatically as weaknesses."
                ),
                "listen_for": (
                    "Self-awareness, nuance and practical adaptation "
                    "strategies."
                ),
            },
            {
                "category": "motivation",
                "category_label": "Motivation",
                "question": (
                    "What type of working environment gives you the most "
                    "energy over time?"
                ),
                "why": (
                    "This helps connect imported motivation scores to actual "
                    "working conditions."
                ),
                "listen_for": (
                    "Drivers, demotivators and environmental preferences."
                ),
            },
        ]

    # -------------------------------------------------------------------------
    # Header assessment/activity information
    # -------------------------------------------------------------------------

    sent_assessments = []

    for result in assessment_results:
        sent_assessments.append({
            "activity": result.assessment_type.title(),
            "status": (
                (result.status or "completed")
                .strip()
                .lower()
            ),
        })

    assessment_keys_in_process = set()
    for result in assessment_results:
        assessment_type = str(
            result.assessment_type or ""
        ).strip().lower()

        if "personality" in assessment_type or "personlig" in assessment_type:
            assessment_keys_in_process.add("personality")
        elif "motivation" in assessment_type:
            assessment_keys_in_process.add("motivation")
        elif "numerical" in assessment_type or "numeric" in assessment_type or "numerisk" in assessment_type:
            assessment_keys_in_process.add("numerical")
        elif "logical" in assessment_type or "logisk" in assessment_type:
            assessment_keys_in_process.add("logical")
        elif "verbal" in assessment_type:
            assessment_keys_in_process.add("verbal")

    assessment_keys_in_process = sorted(assessment_keys_in_process)
    has_personality_assessment_in_process = (
        "personality" in assessment_keys_in_process
    )
    has_motivation_assessment_in_process = (
        "motivation" in assessment_keys_in_process
    )
    has_cognitive_assessments_in_process = any(
        key in assessment_keys_in_process
        for key in ("verbal", "logical", "numerical")
    )

    all_competencies = (
        mq_competencies
        + normalised_personality_competencies
        + normalised_team_style_scores
    )

    combined_questions = (
        build_combined_candidate_questions(
            historical_candidate
        )
    )

    pre_interview_decision_support = (
        historical_candidate
        .ai_pre_interview_decision_support
        or {}
    )

    post_interview_decision_support = (
        historical_candidate
        .ai_post_interview_decision_support
        or {}
    )

    interview_notes = (
        historical_candidate.interview_notes
        or ""
    ).strip()

    has_pre_interview_decision_support = bool(
        (
            pre_interview_decision_support.get(
                "overall_synthesis"
            )
            or ""
        ).strip()
    )

    has_post_interview_decision_support = bool(
        (
            post_interview_decision_support.get(
                "overall_synthesis"
            )
            or ""
        ).strip()
        or any(
            str(value or "").strip()
            for value in (
                post_interview_decision_support.get("content_blocks")
                or {}
            ).values()
        )
    )

    return {
        "company": process.company,
        "process": process,
        "candidate": candidate,

        "historical_candidate": historical_candidate,
        "historical_reports": historical_candidate.reports.all(),
        "assessment_results": assessment_results,

        "is_historical": True,

        # Historical candidates have no live invitation.
        "invitation": None,
        "inv": None,
        "assessment_url": None,
        "activity_events": [],
        "email_logs_by_id": {},

        # Header information.
        "sent_assessments": sent_assessments,
        "assessment_keys_in_process": assessment_keys_in_process,
        "has_personality_assessment_in_process": has_personality_assessment_in_process,
        "has_motivation_assessment_in_process": has_motivation_assessment_in_process,
        "has_cognitive_assessments_in_process": has_cognitive_assessments_in_process,
        "has_completed_cognitive_results": has_completed_cognitive_results,
        "tests_sent_count": assessment_results.count(),
        "tests_completed_count": assessment_results.count(),

        # Shared result flags.
        "has_motivation_results": has_motivation_results,
        "has_personality_results": has_personality_results,
        "has_ability_results": has_ability_results,
        "has_verbal_results": has_verbal_results,
        "has_logical_results": has_logical_results,
        "has_numerical_results": has_numerical_results,
        "has_any_results": has_any_results,
        "all_assessments_completed": all_assessments_completed,

        # ---------------------------------------------------------
        # Final output / decision support
        # ---------------------------------------------------------

        "pre_interview_decision_support": (
            pre_interview_decision_support
        ),

        "pre_interview_decision_support_status": (
            historical_candidate
            .ai_pre_interview_decision_support_status
            or "not_started"
        ),

        "pre_interview_decision_support_generated_at": (
            historical_candidate
            .ai_pre_interview_decision_support_generated_at
        ),

        "has_pre_interview_decision_support": (
            has_pre_interview_decision_support
        ),

        "pre_interview_decision_support_stream_url": reverse(
            (
                "processes:"
                "process_candidate_pre_interview_"
                "decision_support_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "pre_interview_decision_support_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_pre_interview_"
                "decision_support_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "manager_report_interview_comments": visible_manager_report_comments(
            historical_candidate, language,
        ),
        "interview_notes": interview_notes,

        "has_interview_notes": bool(
            interview_notes
        ),

        "interview_notes_updated_at": (
            historical_candidate
            .interview_notes_updated_at
        ),

        "interview_notes_updated_by": (
            historical_candidate
            .interview_notes_updated_by
        ),

        "interview_notes_update_url": reverse(
            (
                "processes:"
                "process_candidate_"
                "interview_notes_update"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "post_interview_decision_support": (
            post_interview_decision_support
        ),

        "post_interview_decision_support_status": (
            historical_candidate
            .ai_post_interview_decision_support_status
            or "not_started"
        ),

        "post_interview_evidence_changed": (
            _post_interview_evidence_changed(historical_candidate, process)
        ),

        "post_interview_decision_support_generated_at": (
            historical_candidate
            .ai_post_interview_decision_support_generated_at
        ),

        "has_post_interview_decision_support": (
            has_post_interview_decision_support
        ),
        "post_interview_context_changed": False,

        "post_interview_decision_support_stream_url": reverse(
            (
                "processes:"
                "process_candidate_post_interview_"
                "decision_support_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "post_interview_decision_support_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_post_interview_"
                "decision_support_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "final_output_refresh_url": reverse(
            (
                "processes:"
                "process_candidate_final_output"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        # ---------------------------------------------------------
        # Historical cognitive AI
        # ---------------------------------------------------------

        "cognitive_interpretation": (
            historical_candidate
            .ai_cognitive_interpretation
            or {}
        ),

        "cognitive_interpretation_status": (
            historical_candidate
            .ai_cognitive_interpretation_status
            or "not_started"
        ),

        "cognitive_interpretation_stream_url": reverse(
            (
                "processes:"
                "process_candidate_cognitive_"
                "interpretation_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "cognitive_interpretation_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_cognitive_"
                "interpretation_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "cognitive_questions": (
            historical_candidate
            .ai_cognitive_questions
            or {}
        ),

        "cognitive_questions_status": (
            historical_candidate
            .ai_cognitive_questions_status
            or "not_started"
        ),

        "cognitive_questions_stream_url": reverse(
            (
                "processes:"
                "process_candidate_cognitive_"
                "questions_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "cognitive_questions_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_cognitive_"
                "questions_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        # ---------------------------------------------------------
        # Combined assessment questions
        # ---------------------------------------------------------

        "combined_questions": (
            combined_questions
        ),

        "combined_question_sections": (
            combined_questions["sections"]
        ),

        "combined_question_count": (
            combined_questions["total_count"]
        ),

        "has_combined_questions": (
            combined_questions["has_questions"]
        ),

        "combined_questions_refresh_url": reverse(
            (
                "processes:"
                "process_candidate_combined_questions"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        # Normalised assessment data.
        "motivation_results": motivation_results,
        "mq_competencies": mq_competencies,
        "personality_competencies": (
            normalised_personality_competencies
        ),
        "team_style_scores": normalised_team_style_scores,
        "all_competencies": all_competencies,
        "ability_results": ability_results,

        "verbal_percentile": verbal_percentile,
        "logical_percentile": logical_percentile,
        "numerical_percentile": numerical_percentile,

        # Existing report builders.
        "motivation_scores": motivation_scores,
        "motivation_insights": motivation_insights,
        "motivation_reports_for_ui": motivation_reports_for_ui,
        "ability_reports_for_ui": ability_reports_for_ui,
        "personality_reports": personality_reports,
        "personality_profile": personality_profile,
        "static_communication_guidance": build_static_communication_guidance(
            personality_profile,
            response_styles,
            language=language,
            selected_traits=project_response_style_trait_names(process),
        ),
        "profile_contrast_analysis": build_profile_contrast_analysis(
            personality_profile,
            language=language,
            source="personality_assessment",
        ),
        "available_reports_count": available_reports_count,

        # General insight data.
        "candidate_insights": candidate_insights,
        "general_insight_input": general_insight_input,

        "top_motivations": top_motivations,
        "top_personality_traits": top_personality_traits,
        "motivation_development_areas": (
            motivation_development_areas
        ),
        "personality_development_areas": (
            personality_development_areas
        ),

        # Historical candidates always use general mode.
        "purpose_report": None,
        "report_mode": "general",
        "context_config": {},
        "show_context_prompt": False,
        "summary_owner": historical_candidate,

        # Compatibility keys expected elsewhere in the template.
        "activities": [],
        "project_results": {},
        "project_scores": [],
        "competency_scores": [],
        "overall_score": None,
        "reports": [],

        # Historical personality AI interpretation
        "personality_interpretation": (
            historical_candidate
            .ai_personality_interpretation
            or {}
        ),

        "team_style_profile": team_style_profile,
        "leadership_report_content": build_leadership_report_content(language, normalised_personality_competencies + normalised_team_style_scores),
        "derailment_report_content": build_derailment_report_content(language, normalised_personality_competencies),

        "personality_interpretation_status": (
            historical_candidate
            .ai_personality_interpretation_status
            or "not_started"
        ),

        "personality_interpretation_stream_url": reverse(
            (
                "processes:"
                "process_candidate_personality_"
                "interpretation_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "personality_interpretation_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_personality_"
                "interpretation_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "manager_report_personality": (
            historical_candidate.ai_manager_report_personality or {}
        ),
        "manager_report_personality_status": (
            historical_candidate.ai_manager_report_personality_status or "not_started"
        ),
        "manager_report_personality_stream_url": reverse(
            "processes:process_candidate_manager_report_personality_stream",
            kwargs={"process_id": process.id, "candidate_id": candidate.id},
        ),
        "manager_report_personality_regenerate_url": reverse(
            "processes:process_candidate_manager_report_personality_regenerate",
            kwargs={"process_id": process.id, "candidate_id": candidate.id},
        ),

        # ---------------------------------------------------------
        # Historical personality questions
        # ---------------------------------------------------------

        "personality_questions": (
            historical_candidate
            .ai_personality_questions
            or {}
        ),

        "personality_questions_status": (
            historical_candidate
            .ai_personality_questions_status
            or "not_started"
        ),

        "selected_personality_traits": (
            historical_candidate
            .selected_personality_traits
            or []
        ),

        "personality_questions_stream_url": reverse(
            (
                "processes:"
                "process_candidate_personality_"
                "questions_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "personality_questions_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_personality_"
                "questions_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "personality_traits_update_url": reverse(
            (
                "processes:"
                "process_candidate_personality_"
                "traits_update"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        # ---------------------------------------------------------
        # Historical motivation AI
        # ---------------------------------------------------------

        "motivation_interpretation": (
            historical_candidate
            .ai_motivation_interpretation
            or {}
        ),

        "motivation_interpretation_status": (
            historical_candidate
            .ai_motivation_interpretation_status
            or "not_started"
        ),

        "motivation_interpretation_stream_url": reverse(
            (
                "processes:"
                "process_candidate_motivation_"
                "interpretation_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "motivation_interpretation_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_motivation_"
                "interpretation_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "motivation_questions": (
            historical_candidate
            .ai_motivation_questions
            or {}
        ),

        "motivation_questions_status": (
            historical_candidate
            .ai_motivation_questions_status
            or "not_started"
        ),

        "motivation_questions_stream_url": reverse(
            (
                "processes:"
                "process_candidate_motivation_"
                "questions_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "motivation_questions_regenerate_url": reverse(
            (
                "processes:"
                "process_candidate_motivation_"
                "questions_regenerate"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),

        "response_styles": response_styles,

        "response_style_segments": range(1, 11),

        "response_style_side_segments": range(1, 6),

        "response_style_guidance": (
            historical_candidate
            .ai_response_style_guidance
            or {}
        ),

        "response_style_guidance_status": (
            historical_candidate
            .ai_response_style_guidance_status
        ),

        "response_style_guidance_stream_url": reverse(
            (
                "processes:process_candidate_"
                "response_style_guidance_stream"
            ),
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate.id,
            },
        ),
    }


@login_required
@require_POST
def process_candidate_summary_regenerate(
    request,
    process_id,
    candidate_id,
):
    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(request.user, process):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        summary_owner = get_object_or_404(
            HistoricalProcessCandidate.objects,
            process=process,
            candidate_id=candidate_id,
        )

    else:
        summary_owner = get_object_or_404(
            TestInvitation.objects,
            process=process,
            candidate_id=candidate_id,
        )

    summary_owner.ai_summary_status = "not_started"
    summary_owner.ai_summary_generated_at = None

    summary_owner.save(
        update_fields=[
            "ai_summary_status",
            "ai_summary_generated_at",
        ]
    )

    return JsonResponse({
        "ok": True,
        "stream_url": reverse(
            "processes:process_candidate_summary_stream",
            kwargs={
                "process_id": process.id,
                "candidate_id": candidate_id,
            },
        ),
    })


@login_required
def process_candidate_cognitive_interpretation_stream(
    request,
    process_id,
    candidate_id,
):
    """
    Stream and save an AI-supported interpretation of the
    candidate's available cognitive assessment results.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            )
            .prefetch_related(
                "assessment_results__scores",
                "assessment_results__import_file",
            ),
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    language_code = get_request_ai_language(
        request
    )
    mark_ai_content_outdated_if_language_changed(
        invitation,
        content_key="cognitive_interpretation",
        result_field="ai_cognitive_interpretation",
        status_field="ai_cognitive_interpretation_status",
        language_code=language_code,
    )

    cognitive_results = (
        build_cognitive_results_for_ai_owner(
            invitation
        )
    )

    if not cognitive_results:
        return JsonResponse(
            {
                "error": (
                    "No cognitive assessment results "
                    "are available for this candidate."
                )
            },
            status=400,
        )

    current_status = (
        invitation.ai_cognitive_interpretation_status
        or "not_started"
    )

    saved_interpretation = (
        invitation.ai_cognitive_interpretation
        or {}
    )

    current_purpose = (
        process.purpose
        or ""
    ).strip().lower()

    saved_purpose = (
        invitation.ai_cognitive_interpretation_purpose
        or ""
    ).strip().lower()

    # Safety check in case the purpose changed without the normal
    # outdated-marking flow being triggered.
    if (
        saved_interpretation
        and current_status == "completed"
        and saved_purpose != current_purpose
    ):
        current_status = "outdated"

        invitation.ai_cognitive_interpretation_status = (
            "outdated"
        )

        invitation.save(update_fields=[
            "ai_cognitive_interpretation_status",
        ])

    # Return a completed saved result without a new OpenAI request.
    if (
        ai_content_language_matches(
            invitation,
            "cognitive_interpretation",
            language_code,
        )
        and should_return_saved_ai_result(
            saved_interpretation,
            current_status,
        )
    ):
        def existing_generator():
            yield json.dumps(
                {
                    "type": "saved_result",
                    "data": saved_interpretation,
                    "status": current_status,
                },
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type=(
                "application/x-ndjson; charset=utf-8"
            ),
        )

        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"

        return response

    if current_status == "generating":
        return JsonResponse(
            {
                "error": (
                    "The cognitive interpretation is "
                    "already being generated."
                )
            },
            status=409,
        )

    invitation.ai_cognitive_interpretation_status = (
        "generating"
    )

    invitation.save(update_fields=[
        "ai_cognitive_interpretation_status",
    ])

    def generator():
        interpretation = (
            create_empty_cognitive_interpretation(
                invitation,
                language_code=language_code,
            )
        )

        received_done_event = False

        try:
            for event in stream_cognitive_interpretation(
                owner=invitation,
                cognitive_results=cognitive_results,
                language_code=language_code,
            ):
                interpretation = (
                    apply_cognitive_interpretation_event(
                        interpretation,
                        event,
                    )
                )

                if event.get("type") == "done":
                    received_done_event = True

                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"

            # Do not save an empty or malformed AI result.
            if not (
                interpretation.get("interpretation")
                or ""
            ).strip():
                raise ValueError(
                    "The AI response did not contain "
                    "a cognitive interpretation."
                )

            if not received_done_event:
                yield json.dumps(
                    {
                        "type": "done",
                    },
                    ensure_ascii=False,
                ) + "\n"

            save_cognitive_interpretation(
                owner=invitation,
                interpretation=interpretation,
                language_code=language_code,
            )

        except Exception as error:
            invitation.ai_cognitive_interpretation_status = (
                "failed"
            )

            invitation.save(update_fields=[
                "ai_cognitive_interpretation_status",
            ])

            yield json.dumps(
                {
                    "type": "error",
                    "message": str(error),
                },
                ensure_ascii=False,
            ) + "\n"

    response = StreamingHttpResponse(
        generator(),
        content_type=(
            "application/x-ndjson; charset=utf-8"
        ),
    )

    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response


@login_required
@require_POST
def process_candidate_cognitive_interpretation_regenerate(
    request,
    process_id,
    candidate_id,
):
    """
    Clear the saved cognitive interpretation and return
    the stream URL for a fresh generation.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )


    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate,
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation,
            process=process,
            candidate_id=candidate_id,
        )

    invitation.ai_cognitive_interpretation_status = (
        "not_started"
    )
    invitation.ai_cognitive_interpretation_generated_at = (
        None
    )
    invitation.ai_cognitive_interpretation_purpose = ""

    invitation.save(
        update_fields=[
            "ai_cognitive_interpretation_status",
            "ai_cognitive_interpretation_generated_at",
            "ai_cognitive_interpretation_purpose",
        ]
    )

    return JsonResponse(
        {
            "ok": True,
            "stream_url": reverse(
                (
                    "processes:"
                    "process_candidate_cognitive_"
                    "interpretation_stream"
                ),
                kwargs={
                    "process_id": process.id,
                    "candidate_id": candidate_id,
                },
            ),
        }
    )


@login_required
def process_candidate_cognitive_questions_stream(
    request,
    process_id,
    candidate_id,
):
    """
    Stream and save AI-supported cognitive questions.

    Cognitive questions are generated and stored independently
    from the cognitive interpretation.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )


    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate,
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation,
            process=process,
            candidate_id=candidate_id,
        )

    language_code = get_request_ai_language(
        request
    )
    mark_ai_content_outdated_if_language_changed(
        invitation,
        content_key="cognitive_questions",
        result_field="ai_cognitive_questions",
        status_field="ai_cognitive_questions_status",
        language_code=language_code,
    )

    cognitive_results = (
        build_cognitive_results_for_ai_owner(
            invitation
        )
    )

    if not cognitive_results:
        return JsonResponse(
            {
                "error": (
                    "No cognitive assessment results "
                    "are available for this candidate."
                )
            },
            status=400,
        )

    current_status = (
        invitation.ai_cognitive_questions_status
        or "not_started"
    )

    saved_result = (
        invitation.ai_cognitive_questions
        or {}
    )

    current_purpose = (
        process.purpose
        or ""
    ).strip().lower()

    saved_purpose = (
        invitation.ai_cognitive_questions_purpose
        or ""
    ).strip().lower()

    # Safety check if the process purpose has changed.
    if (
        saved_result
        and current_status == "completed"
        and saved_purpose != current_purpose
    ):
        current_status = "outdated"

        invitation.ai_cognitive_questions_status = (
            "outdated"
        )

        invitation.save(
            update_fields=[
                "ai_cognitive_questions_status",
            ]
        )

    # Return previously generated questions when available.
    if (
        ai_content_language_matches(
            invitation,
            "cognitive_questions",
            language_code,
        )
        and should_return_saved_ai_result(
            saved_result,
            current_status,
        )
    ):
        def existing_generator():
            yield json.dumps(
                {
                    "type": "saved_result",
                    "data": saved_result,
                    "status": current_status,
                },
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type=(
                "application/x-ndjson; charset=utf-8"
            ),
        )

        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"

        return response

    if current_status == "generating":
        return JsonResponse(
            {
                "error": (
                    "The cognitive questions are "
                    "already being generated."
                )
            },
            status=409,
        )

    invitation.ai_cognitive_questions_status = (
        "generating"
    )

    invitation.save(
        update_fields=[
            "ai_cognitive_questions_status",
        ]
    )

    def generator():
        result = create_empty_cognitive_questions(
            invitation,
            language_code=language_code,
        )

        received_done_event = False

        try:
            for event in stream_cognitive_questions(
                owner=invitation,
                cognitive_results=cognitive_results,
                language_code=language_code,
            ):
                result = apply_cognitive_questions_event(
                    result,
                    event,
                )

                if event.get("type") == "done":
                    received_done_event = True

                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"

            questions = (
                result.get("questions")
                or []
            )

            if not questions:
                raise ValueError(
                    "The AI response did not contain "
                    "valid cognitive questions."
                )

            if not received_done_event:
                yield json.dumps(
                    {
                        "type": "done",
                    },
                    ensure_ascii=False,
                ) + "\n"

            save_cognitive_questions(
                owner=invitation,
                result=result,
                language_code=language_code,
            )

        except Exception as error:
            invitation.ai_cognitive_questions_status = (
                "failed"
            )

            invitation.save(
                update_fields=[
                    "ai_cognitive_questions_status",
                ]
            )

            yield json.dumps(
                {
                    "type": "error",
                    "message": str(error),
                },
                ensure_ascii=False,
            ) + "\n"

    response = StreamingHttpResponse(
        generator(),
        content_type=(
            "application/x-ndjson; charset=utf-8"
        ),
    )

    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response

@login_required
@require_POST
def process_candidate_cognitive_questions_regenerate(
    request,
    process_id,
    candidate_id,
):
    """
    Reset only the cognitive questions and return the
    stream URL for a fresh generation.

    The cognitive interpretation is not changed.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate,
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation,
            process=process,
            candidate_id=candidate_id,
        )

    invitation.ai_cognitive_questions_status = (
        "not_started"
    )

    invitation.ai_cognitive_questions_generated_at = (
        None
    )

    invitation.ai_cognitive_questions_purpose = ""

    invitation.save(
        update_fields=[
            "ai_cognitive_questions_status",
            "ai_cognitive_questions_generated_at",
            "ai_cognitive_questions_purpose",
        ]
    )

    return JsonResponse(
        {
            "ok": True,

            "stream_url": reverse(
                (
                    "processes:"
                    "process_candidate_cognitive_"
                    "questions_stream"
                ),
                kwargs={
                    "process_id": process.id,
                    "candidate_id": candidate_id,
                },
            ),
        }
    )


@login_required
def process_candidate_motivation_interpretation_stream(
    request,
    process_id,
    candidate_id,
):
    """
    Stream and save an AI-supported interpretation of the
    candidate's motivation assessment results.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            )
            .prefetch_related(
                "assessment_results__scores",
                "assessment_results__import_file",
            ),
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    language_code = get_request_ai_language(
        request
    )
    mark_ai_content_outdated_if_language_changed(
        invitation,
        content_key="motivation_interpretation",
        result_field="ai_motivation_interpretation",
        status_field="ai_motivation_interpretation_status",
        language_code=language_code,
    )

    motivation_results = (
        build_motivation_results_for_ai_owner(
            invitation
        )
    )

    if not motivation_results:
        return JsonResponse(
            {
                "error": (
                    "No motivation assessment results "
                    "are available for this candidate."
                )
            },
            status=400,
        )

    current_status = (
        invitation.ai_motivation_interpretation_status
        or "not_started"
    )

    saved_interpretation = (
        invitation.ai_motivation_interpretation
        or {}
    )

    current_purpose = (
        process.purpose
        or ""
    ).strip().lower()

    saved_purpose = (
        invitation.ai_motivation_interpretation_purpose
        or ""
    ).strip().lower()

    # Extra safety if the purpose changed without the normal
    # outdated-marking flow being triggered.
    if (
        saved_interpretation
        and current_status == "completed"
        and saved_purpose != current_purpose
    ):
        current_status = "outdated"

        invitation.ai_motivation_interpretation_status = (
            "outdated"
        )

        invitation.save(update_fields=[
            "ai_motivation_interpretation_status",
        ])

    # Return an existing completed interpretation.
    if (
        ai_content_language_matches(
            invitation,
            "motivation_interpretation",
            language_code,
        )
        and should_return_saved_ai_result(
            saved_interpretation,
            current_status,
        )
    ):
        def existing_generator():
            yield json.dumps(
                {
                    "type": "saved_result",
                    "data": saved_interpretation,
                    "status": current_status,
                },
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type=(
                "application/x-ndjson; charset=utf-8"
            ),
        )

        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"

        return response

    if current_status == "generating":
        return JsonResponse(
            {
                "error": (
                    "The motivation interpretation is "
                    "already being generated."
                )
            },
            status=409,
        )

    invitation.ai_motivation_interpretation_status = (
        "generating"
    )

    invitation.save(update_fields=[
        "ai_motivation_interpretation_status",
    ])

    def generator():
        interpretation = (
            create_empty_motivation_interpretation(
                invitation,
                language_code=language_code,
            )
        )

        received_done_event = False

        try:
            for event in stream_motivation_interpretation(
                owner=invitation,
                motivation_results=motivation_results,
                language_code=language_code,
            ):
                interpretation = (
                    apply_motivation_interpretation_event(
                        interpretation,
                        event,
                    )
                )

                if event.get("type") == "done":
                    received_done_event = True

                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"

            if not (
                interpretation.get("interpretation")
                or ""
            ).strip():
                raise ValueError(
                    "The AI response did not contain "
                    "a motivation interpretation."
                )

            if not received_done_event:
                yield json.dumps(
                    {
                        "type": "done",
                    },
                    ensure_ascii=False,
                ) + "\n"

            save_motivation_interpretation(
                owner=invitation,
                interpretation=interpretation,
                language_code=language_code,
            )

        except Exception as error:
            invitation.ai_motivation_interpretation_status = (
                "failed"
            )

            invitation.save(update_fields=[
                "ai_motivation_interpretation_status",
            ])

            yield json.dumps(
                {
                    "type": "error",
                    "message": str(error),
                },
                ensure_ascii=False,
            ) + "\n"

    response = StreamingHttpResponse(
        generator(),
        content_type=(
            "application/x-ndjson; charset=utf-8"
        ),
    )

    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response


@login_required
@require_POST
def process_candidate_motivation_interpretation_regenerate(
    request,
    process_id,
    candidate_id,
):
    """
    Clear the saved motivation interpretation and return
    the stream URL for a fresh generation.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate,
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation,
            process=process,
            candidate_id=candidate_id,
        )

    invitation.ai_motivation_interpretation_status = (
        "not_started"
    )
    invitation.ai_motivation_interpretation_generated_at = (
        None
    )
    invitation.ai_motivation_interpretation_purpose = ""


    invitation.save(update_fields=[
        "ai_motivation_interpretation_status",
        "ai_motivation_interpretation_generated_at",
        "ai_motivation_interpretation_purpose",
    ])

    return JsonResponse(
        {
            "ok": True,
            "stream_url": reverse(
                (
                    "processes:"
                    "process_candidate_motivation_"
                    "interpretation_stream"
                ),
                kwargs={
                    "process_id": process.id,
                    "candidate_id": candidate_id,
                },
            ),
        }
    )

@login_required
def process_candidate_motivation_questions_stream(
    request,
    process_id,
    candidate_id,
):
    """
    Stream and save AI-supported motivation questions.

    Motivation questions are generated and stored independently
    from the motivation interpretation.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            )
            .prefetch_related(
                "assessment_results__scores",
                "assessment_results__import_file",
            ),
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    language_code = get_request_ai_language(
        request
    )
    mark_ai_content_outdated_if_language_changed(
        invitation,
        content_key="motivation_questions",
        result_field="ai_motivation_questions",
        status_field="ai_motivation_questions_status",
        language_code=language_code,
    )

    motivation_results = (
        build_motivation_results_for_ai_owner(
            invitation
        )
    )

    if not motivation_results:
        return JsonResponse(
            {
                "error": (
                    "No motivation assessment results "
                    "are available for this candidate."
                )
            },
            status=400,
        )

    current_status = (
        invitation.ai_motivation_questions_status
        or "not_started"
    )

    saved_result = (
        invitation.ai_motivation_questions
        or {}
    )

    current_purpose = (
        process.purpose
        or ""
    ).strip().lower()

    saved_purpose = (
        invitation.ai_motivation_questions_purpose
        or ""
    ).strip().lower()

    # Safety check if the process purpose has changed.
    if (
        saved_result
        and current_status == "completed"
        and saved_purpose != current_purpose
    ):
        current_status = "outdated"

        invitation.ai_motivation_questions_status = (
            "outdated"
        )

        invitation.save(
            update_fields=[
                "ai_motivation_questions_status",
            ]
        )

    # Return previously generated questions when available.
    if (
        ai_content_language_matches(
            invitation,
            "motivation_questions",
            language_code,
        )
        and should_return_saved_ai_result(
            saved_result,
            current_status,
        )
    ):
        def existing_generator():
            yield json.dumps(
                {
                    "type": "saved_result",
                    "data": saved_result,
                    "status": current_status,
                },
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type=(
                "application/x-ndjson; charset=utf-8"
            ),
        )

        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"

        return response

    if current_status == "generating":
        return JsonResponse(
            {
                "error": (
                    "The motivation questions are "
                    "already being generated."
                )
            },
            status=409,
        )

    invitation.ai_motivation_questions_status = (
        "generating"
    )

    invitation.save(
        update_fields=[
            "ai_motivation_questions_status",
        ]
    )

    def generator():
        result = create_empty_motivation_questions(
            invitation,
            language_code=language_code,
        )

        received_done_event = False

        try:
            for event in stream_motivation_questions(
                owner=invitation,
                motivation_results=motivation_results,
                language_code=language_code,
            ):
                result = apply_motivation_questions_event(
                    result,
                    event,
                )

                if event.get("type") == "done":
                    received_done_event = True

                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"

            questions = (
                result.get("questions")
                or []
            )

            if not questions:
                raise ValueError(
                    "The AI response did not contain "
                    "valid motivation questions."
                )

            if not received_done_event:
                yield json.dumps(
                    {
                        "type": "done",
                    },
                    ensure_ascii=False,
                ) + "\n"

            save_motivation_questions(
                owner=invitation,
                result=result,
                language_code=language_code,
            )

        except Exception as error:
            invitation.ai_motivation_questions_status = (
                "failed"
            )

            invitation.save(
                update_fields=[
                    "ai_motivation_questions_status",
                ]
            )

            yield json.dumps(
                {
                    "type": "error",
                    "message": str(error),
                },
                ensure_ascii=False,
            ) + "\n"

    response = StreamingHttpResponse(
        generator(),
        content_type=(
            "application/x-ndjson; charset=utf-8"
        ),
    )

    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response


def get_candidate_ai_owner(
    process,
    candidate_id,
):
    """
    Return the model instance that owns candidate AI content.

    Active process:
        TestInvitation

    Historical process:
        HistoricalProcessCandidate
    """

    if process.is_historical:
        return get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    return get_object_or_404(
        TestInvitation.objects.select_related(
            "candidate",
            "process",
        ),
        process=process,
        candidate_id=candidate_id,
    )


@login_required
@require_POST
def process_candidate_motivation_questions_regenerate(
    request,
    process_id,
    candidate_id,
):
    """
    Reset only the motivation questions and return the
    stream URL for a fresh generation.

    The motivation interpretation is not changed.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )


    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate,
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation,
            process=process,
            candidate_id=candidate_id,
        )

    invitation.ai_motivation_questions_status = (
        "not_started"
    )

    invitation.ai_motivation_questions_generated_at = (
        None
    )

    invitation.ai_motivation_questions_purpose = ""

    invitation.save(
        update_fields=[
            "ai_motivation_questions_status",
            "ai_motivation_questions_generated_at",
            "ai_motivation_questions_purpose",
        ]
    )

    return JsonResponse(
        {
            "ok": True,
            "stream_url": reverse(
                (
                    "processes:"
                    "process_candidate_motivation_"
                    "questions_stream"
                ),
                kwargs={
                    "process_id": process.id,
                    "candidate_id": candidate_id,
                },
            ),
        }
    )


@login_required
def process_candidate_personality_interpretation_stream(
    request,
    process_id,
    candidate_id,
):
    """
    Stream and save an AI-supported interpretation of the
    candidate's personality trait profile.

    Supports both:
    - active TestInvitation candidates
    - imported HistoricalProcessCandidate candidates
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    # ---------------------------------------------------------
    # FIND THE CORRECT OWNER
    # ---------------------------------------------------------

    if process.is_historical:
        owner = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            )
            .prefetch_related(
                "assessment_results__scores",
                "assessment_results__import_file",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    else:
        owner = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    language_code = get_request_ai_language(request)
    mark_ai_content_outdated_if_language_changed(
        owner,
        content_key="personality_interpretation",
        result_field="ai_personality_interpretation",
        status_field="ai_personality_interpretation_status",
        language_code=language_code,
    )

    # ---------------------------------------------------------
    # BUILD PERSONALITY EVIDENCE
    # ---------------------------------------------------------

    personality_results = (
        build_personality_results_for_ai_owner(
            owner
        )
    )

    if not personality_results:
        return JsonResponse(
            {
                "error": (
                    "No personality assessment results "
                    "are available for this candidate."
                )
            },
            status=400,
        )

    # ---------------------------------------------------------
    # CURRENT SAVED STATE
    # ---------------------------------------------------------

    current_status = (
        owner.ai_personality_interpretation_status
        or "not_started"
    )

    saved_interpretation = (
        owner.ai_personality_interpretation
        or {}
    )

    current_purpose = normalize_purpose_key(
        process.purpose
    )

    saved_purpose = normalize_purpose_key(
        owner.ai_personality_interpretation_purpose
    )

    # Safety check in case the purpose changed without the normal
    # outdated-marking flow being triggered.
    if (
        saved_interpretation
        and current_status == "completed"
        and saved_purpose != current_purpose
    ):
        current_status = "outdated"

        owner.ai_personality_interpretation_status = (
            "outdated"
        )

        owner.save(update_fields=[
            "ai_personality_interpretation_status",
        ])

    # ---------------------------------------------------------
    # RETURN SAVED RESULT
    # ---------------------------------------------------------

    force_regeneration = request.GET.get("force") == "1"

    if (
        not force_regeneration
        and ai_content_language_matches(
            owner,
            "personality_interpretation",
            language_code,
        )
        and should_return_saved_ai_result(
            saved_interpretation,
            current_status,
        )
    ):
        def existing_generator():
            yield json.dumps(
                {
                    "type": "saved_result",
                    "data": saved_interpretation,
                    "status": current_status,
                },
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type=(
                "application/x-ndjson; charset=utf-8"
            ),
        )

        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"

        return response

    # ---------------------------------------------------------
    # PREVENT DUPLICATE GENERATION
    # ---------------------------------------------------------

    if current_status == "generating":
        return JsonResponse(
            {
                "error": (
                    "The personality interpretation is "
                    "already being generated."
                )
            },
            status=409,
        )

    owner.ai_personality_interpretation_status = (
        "generating"
    )

    owner.save(update_fields=[
        "ai_personality_interpretation_status",
    ])

    # ---------------------------------------------------------
    # STREAM GENERATION
    # ---------------------------------------------------------

    def generator():
        interpretation = (
            create_empty_personality_interpretation(
                owner,
                language_code=language_code,
            )
        )

        received_done_event = False

        try:
            for event in stream_personality_interpretation(
                owner=owner,
                personality_results=personality_results,
                language_code=language_code,
            ):
                interpretation = (
                    apply_personality_interpretation_event(
                        interpretation,
                        event,
                    )
                )

                if event.get("type") == "done":
                    received_done_event = True

                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"

            if not (
                interpretation.get(
                    "interpretation"
                )
                or ""
            ).strip():
                raise ValueError(
                    "The AI response did not contain "
                    "a personality interpretation."
                )

            if not received_done_event:
                yield json.dumps(
                    {
                        "type": "done",
                    },
                    ensure_ascii=False,
                ) + "\n"

            save_personality_interpretation(
                owner=owner,
                interpretation=interpretation,
                language_code=language_code,
            )

        except Exception as error:
            owner.ai_personality_interpretation_status = (
                "failed"
            )

            owner.save(update_fields=[
                "ai_personality_interpretation_status",
            ])

            yield json.dumps(
                {
                    "type": "error",
                    "message": str(error),
                },
                ensure_ascii=False,
            ) + "\n"

    response = StreamingHttpResponse(
        generator(),
        content_type=(
            "application/x-ndjson; charset=utf-8"
        ),
    )

    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response


@login_required
@require_POST
def process_candidate_personality_interpretation_regenerate(
    request,
    process_id,
    candidate_id,
):
    """
    Clear the saved personality interpretation and return
    the stream URL for a fresh generation.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        owner = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    else:
        owner = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    owner.ai_personality_interpretation_status = (
        "not_started"
    )

    owner.ai_personality_interpretation_generated_at = (
        None
    )

    owner.ai_personality_interpretation_purpose = ""

    owner.save(update_fields=[
        "ai_personality_interpretation_status",
        "ai_personality_interpretation_generated_at",
        "ai_personality_interpretation_purpose",
    ])

    return JsonResponse(
        {
            "ok": True,

            "stream_url": reverse(
                (
                    "processes:"
                    "process_candidate_personality_"
                    "interpretation_stream"
                ),
                kwargs={
                    "process_id": process.id,
                    "candidate_id": candidate_id,
                },
            ),
        }
    )


@login_required
def process_candidate_manager_report_personality_stream(
    request,
    process_id,
    candidate_id,
):
    process = get_object_or_404(TestProcess, pk=process_id)
    if not user_can_access_process(request.user, process):
        return HttpResponseForbidden("You do not have access to this project.")

    owner_model = (
        HistoricalProcessCandidate if process.is_historical else TestInvitation
    )
    owner = get_object_or_404(
        owner_model.objects.select_related("candidate", "process"),
        process=process,
        candidate_id=candidate_id,
    )
    language_code = get_request_ai_language(request)
    mark_ai_content_outdated_if_language_changed(
        owner,
        content_key="manager_report_personality",
        result_field="ai_manager_report_personality",
        status_field="ai_manager_report_personality_status",
        language_code=language_code,
    )

    personality_results = build_personality_results_for_ai_owner(owner)
    if not personality_results:
        return JsonResponse(
            {"error": "No personality assessment results are available for this candidate."},
            status=400,
        )

    saved = owner.ai_manager_report_personality or {}
    generated_at = owner.ai_manager_report_personality_generated_at
    context_updated_at = getattr(getattr(process, "role_context", None), "updated_at", None)
    notes_updated_at = getattr(owner, "interview_notes_updated_at", None)
    latest_question_note = None
    if not process.is_historical:
        from .interview_question_models import InterviewQuestionNote
        latest_question_note = (
            InterviewQuestionNote.objects
            .filter(process=process, candidate=owner.candidate)
            .exclude(note="")
            .aggregate(latest=Max("updated_at"))
            .get("latest")
        )

    is_current = (
        bool(saved)
        and owner.ai_manager_report_personality_status == "completed"
        and ai_content_language_matches(owner, "manager_report_personality", language_code)
        and normalize_purpose_key(owner.ai_manager_report_personality_purpose)
        == normalize_purpose_key(process.purpose)
        and not (context_updated_at and generated_at and context_updated_at > generated_at)
        and not (notes_updated_at and generated_at and notes_updated_at > generated_at)
        and not (latest_question_note and generated_at and latest_question_note > generated_at)
    )
    if is_current:
        def existing_generator():
            yield json.dumps(
                {"type": "saved_result", "data": saved, "status": "completed"},
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type="application/x-ndjson; charset=utf-8",
        )
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response

    if owner.ai_manager_report_personality_status == "generating":
        return JsonResponse(
            {"error": "Manager-report personality content is already being generated."},
            status=409,
        )

    owner.ai_manager_report_personality_status = "generating"
    owner.save(update_fields=["ai_manager_report_personality_status"])

    def generator():
        result = empty_manager_report_personality()
        received = set()
        received_done = False
        pending_events = []
        expected = {
            (theme["key"], part)
            for theme in PERSONALITY_MANAGER_REPORT_THEMES
            for part in ("testbild", "candidate_describes")
        }
        try:
            for event in stream_manager_report_personality(
                owner=owner,
                language_code=language_code,
            ):
                result = apply_manager_report_personality_event(result, event)
                if event.get("type") == "done":
                    received_done = True
                elif event.get("type") == "manager_report_personality_text":
                    field = (event.get("theme"), event.get("part"))
                    if field in expected:
                        received.add(field)
                pending_events.append(event)

            if not received_done or received != expected:
                missing = sorted(expected - received)
                raise ValueError(
                    "The AI response was incomplete; the previous manager "
                    "report was kept. Missing fields: "
                    + ", ".join(f"{theme}/{part}" for theme, part in missing)
                )

            save_manager_report_personality(
                owner=owner,
                result=result,
                language_code=language_code,
            )
            for event in pending_events:
                yield json.dumps(event, ensure_ascii=False) + "\n"
            yield json.dumps({
                "type": "manager_report_personality_complete",
                "data": result,
            }, ensure_ascii=False) + "\n"
        except Exception as error:
            owner.ai_manager_report_personality_status = "failed"
            owner.save(update_fields=["ai_manager_report_personality_status"])
            yield json.dumps({"type": "error", "message": str(error)}, ensure_ascii=False) + "\n"


    response = StreamingHttpResponse(
        generator(),
        content_type="application/x-ndjson; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@login_required
@require_POST
def process_candidate_manager_report_personality_regenerate(
    request,
    process_id,
    candidate_id,
):
    process = get_object_or_404(TestProcess, pk=process_id)
    if not user_can_access_process(request.user, process):
        return HttpResponseForbidden("You do not have access to this project.")

    owner_model = (
        HistoricalProcessCandidate if process.is_historical else TestInvitation
    )
    owner = get_object_or_404(
        owner_model.objects.select_related("candidate", "process"),
        process=process,
        candidate_id=candidate_id,
    )
    owner.ai_manager_report_personality_status = "not_started"
    owner.ai_manager_report_personality_generated_at = None
    owner.ai_manager_report_personality_purpose = ""
    owner.save(update_fields=[
        "ai_manager_report_personality_status",
        "ai_manager_report_personality_generated_at",
        "ai_manager_report_personality_purpose",
    ])
    return JsonResponse({
        "ok": True,
        "stream_url": reverse(
            "processes:process_candidate_manager_report_personality_stream",
            kwargs={"process_id": process.id, "candidate_id": candidate_id},
        ),
    })

@login_required
def process_candidate_personality_questions_stream(
    request,
    process_id,
    candidate_id,
):
    """
    Stream and save AI-supported personality trait suggestions
    and purpose-aware questions.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            )
            .prefetch_related(
                "assessment_results__scores",
                "assessment_results__import_file",
            ),
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    language_code = get_request_ai_language(request)
    mark_ai_content_outdated_if_language_changed(
        invitation,
        content_key="personality_questions",
        result_field="ai_personality_questions",
        status_field="ai_personality_questions_status",
        language_code=language_code,
    )

    personality_results = (
        build_personality_question_traits_for_ai_owner(
            invitation
        )
    )

    if not personality_results:
        return JsonResponse(
            {
                "error": (
                    "No personality assessment results "
                    "are available for this candidate."
                )
            },
            status=400,
        )

    current_status = (
        invitation.ai_personality_questions_status
        or "not_started"
    )

    saved_result = (
        invitation.ai_personality_questions
        or {}
    )

    current_purpose = (
        process.purpose
        or ""
    ).strip().lower()

    saved_purpose = (
        invitation.ai_personality_questions_purpose
        or ""
    ).strip().lower()

    if (
        saved_result
        and current_status == "completed"
        and saved_purpose != current_purpose
    ):
        current_status = "outdated"

        invitation.ai_personality_questions_status = (
            "outdated"
        )

        invitation.save(update_fields=[
            "ai_personality_questions_status",
        ])

    if (
        ai_content_language_matches(
            invitation,
            "personality_questions",
            language_code,
        )
        and should_return_saved_ai_result(
            saved_result,
            current_status,
        )
    ):
        def existing_generator():
            yield json.dumps(
                {
                    "type": "saved_result",
                    "data": saved_result,
                    "status": current_status,
                },
                ensure_ascii=False,
            ) + "\n"

        response = StreamingHttpResponse(
            existing_generator(),
            content_type=(
                "application/x-ndjson; charset=utf-8"
            ),
        )

        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"

        return response

    if current_status == "generating":
        return JsonResponse(
            {
                "error": (
                    "The personality questions are "
                    "already being generated."
                )
            },
            status=409,
        )

    invitation.ai_personality_questions_status = (
        "generating"
    )

    invitation.save(update_fields=[
        "ai_personality_questions_status",
    ])

    def generator():
        result = create_empty_personality_questions(
            invitation,
            language_code=language_code,
        )

        received_done_event = False

        try:
            for event in stream_personality_questions(
                owner=invitation,
                personality_results=personality_results,
                language_code=language_code,
            ):
                result = apply_personality_questions_event(
                    result,
                    event,
                )

                if event.get("type") == "done":
                    received_done_event = True

                yield json.dumps(
                    event,
                    ensure_ascii=False,
                ) + "\n"

            selected_traits = (
                result.get("selected_traits")
                or []
            )

            questions = (
                result.get("questions")
                or []
            )

            # ---------------------------------------------------------
            # Validate only Talena's technical/product requirements.
            #
            # Administrators control:
            # - how many questions are generated
            # - how traits are used across questions
            # - whether every selected trait needs question coverage
            #
            # Talena only requires:
            # - at least one valid selected trait
            # - no more than six selected traits because the UI
            #   currently supports a maximum of six
            # - at least one valid question
            # ---------------------------------------------------------

            if not (
                1 <= len(selected_traits) <= 6
            ):
                raise ValueError(
                    "The personality trait selection was invalid."
                )

            if not questions:
                raise ValueError(
                    "The AI response did not contain "
                    "valid personality questions."
                )

            if not received_done_event:
                yield json.dumps(
                    {
                        "type": "done",
                    },
                    ensure_ascii=False,
                ) + "\n"

            save_personality_questions(
                owner=invitation,
                result=result,
                language_code=language_code,
            )

        except Exception as error:
            invitation.ai_personality_questions_status = (
                "failed"
            )

            invitation.save(update_fields=[
                "ai_personality_questions_status",
            ])

            yield json.dumps(
                {
                    "type": "error",
                    "message": str(error),
                },
                ensure_ascii=False,
            ) + "\n"

    response = StreamingHttpResponse(
        generator(),
        content_type=(
            "application/x-ndjson; charset=utf-8"
        ),
    )

    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response


@login_required
@require_POST
def process_candidate_personality_questions_regenerate(
    request,
    process_id,
    candidate_id,
):
    """
    Clear the saved personality questions and return
    the stream URL for a fresh generation.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate,
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation,
            process=process,
            candidate_id=candidate_id,
        )

    invitation.ai_personality_questions_status = (
        "not_started"
    )
    invitation.ai_personality_questions_generated_at = (
        None
    )
    invitation.ai_personality_questions_purpose = ""

    invitation.save(update_fields=[
        "ai_personality_questions_status",
        "ai_personality_questions_generated_at",
        "ai_personality_questions_purpose",
    ])

    return JsonResponse(
        {
            "ok": True,
            "stream_url": reverse(
                (
                    "processes:"
                    "process_candidate_personality_"
                    "questions_stream"
                ),
                kwargs={
                    "process_id": process.id,
                    "candidate_id": candidate_id,
                },
            ),
        }
    )


@login_required
@require_POST
def process_candidate_personality_traits_update(
    request,
    process_id,
    candidate_id,
):
    """
    Save the user's personality trait selection.

    An empty list means that Talena should choose relevant
    traits automatically when questions are generated.
    """

    process = get_object_or_404(
        TestProcess,
        pk=process_id,
    )

    if not user_can_access_process(
        request.user,
        process,
    ):
        return HttpResponseForbidden(
            "You do not have access to this project."
        )

    if process.is_historical:
        invitation = get_object_or_404(
            HistoricalProcessCandidate.objects
            .select_related(
                "candidate",
                "process",
            )
            .prefetch_related(
                "assessment_results__scores",
                "assessment_results__import_file",
            ),
            process=process,
            candidate_id=candidate_id,
        )
    else:
        invitation = get_object_or_404(
            TestInvitation.objects.select_related(
                "candidate",
                "process",
            ),
            process=process,
            candidate_id=candidate_id,
        )

    try:
        payload = json.loads(
            request.body.decode("utf-8")
            or "{}"
        )
    except json.JSONDecodeError:
        return JsonResponse(
            {
                "error": "Invalid JSON payload."
            },
            status=400,
        )

    raw_traits = payload.get("traits")

    if not isinstance(raw_traits, list):
        return JsonResponse(
            {
                "error": (
                    "Traits must be supplied as a list."
                )
            },
            status=400,
        )
    
    personality_results = (
        build_personality_question_traits_for_ai_owner(
            invitation
        )
    )

    selected_traits = (
        normalise_selected_traits(
            selected_traits=raw_traits,
            available_results=personality_results,
        )
    )

    # Zero selected traits means automatic selection.
    # A manual selection may contain no more than six traits.
    if len(selected_traits) > 6:
        return JsonResponse(
            {
                "error": (
                    "Select no more than six "
                    "available personality traits."
                )
            },
            status=400,
        )

    invitation.selected_personality_traits = (
        selected_traits
    )

    invitation.ai_personality_questions_status = (
        "outdated"
        if invitation.ai_personality_questions
        else "not_started"
    )

    invitation.save(
        update_fields=[
            "selected_personality_traits",
            "ai_personality_questions_status",
        ]
    )

    return JsonResponse(
        {
            "ok": True,
            "selected_traits": selected_traits,
            "selection_mode": (
                "manual"
                if selected_traits
                else "automatic"
            ),
            "questions_status": (
                invitation
                .ai_personality_questions_status
            ),
        }
    )
