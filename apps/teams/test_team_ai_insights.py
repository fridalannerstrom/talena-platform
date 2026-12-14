from django.test import SimpleTestCase

from apps.core.ai.prompt_templates import AI_PROMPT_REGISTRY
from apps.teams.ai_insights import _validate_collaboration_output


class TeamAIPromptRegistryTests(SimpleTestCase):
    def test_team_insights_have_independent_swedish_and_english_prompts(self):
        communication = AI_PROMPT_REGISTRY["team_communication_styles"]
        collaboration = AI_PROMPT_REGISTRY["team_collaboration"]

        self.assertEqual(communication["category"], "Teams")
        self.assertEqual(collaboration["category"], "Teams")
        self.assertEqual(set(communication["defaults"]), {"sv", "en"})
        self.assertEqual(set(collaboration["defaults"]), {"sv", "en"})
        self.assertNotEqual(
            communication["defaults"]["en"],
            collaboration["defaults"]["en"],
        )
        self.assertIn("communication styles", communication["defaults"]["en"])
        self.assertIn("collaboration", collaboration["defaults"]["en"])

    def test_prompts_prohibit_individual_claims_and_fabricated_missing_data(self):
        for key in ("team_communication_styles", "team_collaboration"):
            for language in ("sv", "en"):
                prompt = AI_PROMPT_REGISTRY[key]["defaults"][language].lower()
                self.assertTrue(
                    "enskilda personer" in prompt or "individuals" in prompt
                )
                self.assertTrue(
                    "saknade resultat" in prompt or "missing results" in prompt
                )



class TeamCollaborationOutputValidationTests(SimpleTestCase):
    def make_output(self, team_words=450, individual_words=117, second_member=False):
        output = [
            "Teamet som helhet",
            " ".join(["samarbete"] * team_words),
            "Individuella teambidrag",
            "Person 1",
            " ".join(["preferens"] * individual_words),
        ]
        if second_member:
            output.extend(["Person 2", "Individuella resultat saknas."])
        return "\\n".join(output)

    def test_accepts_complete_team_and_individual_sections(self):
        _validate_collaboration_output(
            self.make_output(),
            [{"has_usable_results": True}],
            "sv",
        )

    def test_rejects_team_section_that_is_too_short(self):
        with self.assertRaisesRegex(ValueError, "för kort"):
            _validate_collaboration_output(
                self.make_output(team_words=80),
                [{"has_usable_results": True}],
                "sv",
            )

    def test_rejects_individual_section_that_is_too_short(self):
        with self.assertRaisesRegex(ValueError, "för kort"):
            _validate_collaboration_output(
                self.make_output(individual_words=80),
                [{"has_usable_results": True}],
                "sv",
            )

    def test_missing_result_notice_does_not_require_an_individual_analysis(self):
        _validate_collaboration_output(
            self.make_output(second_member=True),
            [
                {"has_usable_results": True},
                {"has_usable_results": False},
            ],
            "sv",
        )
