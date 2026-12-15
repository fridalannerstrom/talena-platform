from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.core.ai.personality_ai_evidence import (
    build_owner_personality_ai_evidence,
    extract_owner_personality_results,
)
from apps.core.ai.personality_questions import extract_personality_question_traits


class HistoricalPersonalityParityTests(SimpleTestCase):
    def test_same_scores_use_same_extraction_and_evidence(self):
        competencies = [
            {"competency": "Adaptability", "sten": 4, "sten_rounded": 4},
            {"competency": "Resilience", "sten": 3, "sten_rounded": 3},
            {"competency": "Teamwork", "sten": 7, "sten_rounded": 7},
            {"competency": "Reliability", "sten": 4, "sten_rounded": 4},
        ]
        live = SimpleNamespace(
            process=SimpleNamespace(is_historical=False),
            sova_activities=[{
                "activity": "Personality Assessment", "competencies": competencies,
            }],
        )
        historical = SimpleNamespace(process=SimpleNamespace(is_historical=True))
        profile = {"personality_competencies": competencies, "team_style_scores": []}
        with patch(
            "apps.processes.services.candidate_profile.build_historical_candidate_profile",
            return_value=profile,
        ):
            self.assertEqual(
                extract_owner_personality_results(live),
                extract_owner_personality_results(historical),
            )
            self.assertEqual(
                extract_personality_question_traits(live),
                extract_personality_question_traits(historical),
            )
            self.assertEqual(
                build_owner_personality_ai_evidence(live),
                build_owner_personality_ai_evidence(historical),
            )

    def test_missing_sten_is_not_taken_from_team_style_score(self):
        historical = SimpleNamespace(process=SimpleNamespace(is_historical=True))
        profile = {
            "personality_competencies": [],
            "team_style_scores": [{
                "competency": "Connector", "sten": None, "stive": 4,
                "stive_rounded": 4,
            }],
        }
        with patch(
            "apps.processes.services.candidate_profile.build_historical_candidate_profile",
            return_value=profile,
        ):
            self.assertEqual(extract_owner_personality_results(historical), [])
