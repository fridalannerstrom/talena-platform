from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.core.ai.personality_question_definition_grounding_policy import (
    _build_final_result_summary_grounding,
    _finalise_parent_trait_prompt,
)
from apps.core.ai.personality_question_context_quality_policy import (
    _repair_questions,
    _review_questions,
    _model_json,
)
from apps.core.ai.personality_question_source_boundary import (
    PERSONALITY_QUESTION_SOURCE_BOUNDARY,
)


class PersonalityQuestionSourceBoundaryTests(SimpleTestCase):
    def test_parent_trait_prompt_separates_role_and_history(self):
        owner = SimpleNamespace(selected_personality_traits=["Cooperative"])
        context = "Ansvara för och utveckla TEKO:s interna och externa kommunikation."
        with patch(
            "apps.core.ai.personality_question_definition_grounding_policy."
            "_render_question_result_summaries",
            return_value="Cooperative: adapts communication to stakeholders.",
        ), patch(
            "apps.core.ai.personality_question_definition_grounding_policy."
            "build_shared_ai_context",
            return_value={"context_text": context, "has_context": True},
        ):
            prompt = _build_final_result_summary_grounding(owner=owner, language_code="sv")
        self.assertIn(context, prompt)
        self.assertIn(PERSONALITY_QUESTION_SOURCE_BOUNDARY, prompt)
        self.assertIn("not evidence of the candidate's employment", prompt)
        self.assertIn("comparable setting", prompt)

    def test_missing_summary_keeps_boundary_for_parent_traits(self):
        owner = SimpleNamespace(selected_personality_traits=["Cooperative"])
        with patch(
            "apps.core.ai.personality_question_definition_grounding_policy."
            "_build_final_result_summary_grounding",
            return_value="",
        ):
            prompt = _finalise_parent_trait_prompt("Original", owner=owner, language_code="en")
        self.assertIn(PERSONALITY_QUESTION_SOURCE_BOUNDARY, prompt)

    def test_competency_prompt_unchanged(self):
        owner = SimpleNamespace(selected_personality_traits=["competency::Planning"])
        with patch(
            "apps.core.ai.personality_question_definition_grounding_policy."
            "_build_final_result_summary_grounding",
            return_value="",
        ):
            self.assertEqual(
                _finalise_parent_trait_prompt("Original", owner=owner, language_code="en"),
                "Original",
            )

    def test_review_and_repair_instructions_check_source_confusion(self):
        args = {
            "questions": [{"question": "When did you develop TEKO's communication?"}],
            "selected_traits": ["Cooperative"],
            "result_summaries": "Cooperative: adapts communication.",
            "context": "Ansvara för TEKO:s kommunikation.",
        }
        module = "apps.core.ai.personality_question_context_quality_policy"
        with patch(module + "._model_json", return_value={}) as model, patch(
            "apps.core.ai.prompt_templates.get_ai_prompt_instructions", return_value="",
        ):
            _review_questions(**args)
            _repair_questions(**args, failed_indices=[1], language_code="sv")
        self.assertIn("Reject questions", model.call_args_list[0].args[0])
        self.assertIn("Never imply", model.call_args_list[1].args[0])

    def test_model_calls_include_boundary(self):
        with patch(
            "apps.core.ai.personality_question_context_quality_policy.get_openai_client"
        ) as client, patch(
            "apps.core.ai.personality_question_context_quality_policy.get_chat_model",
            return_value="test",
        ):
            client.return_value.chat.completions.create.return_value = SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))]
            )
            _model_json("Review", {})
        messages = client.return_value.chat.completions.create.call_args.kwargs["messages"]
        self.assertIn(PERSONALITY_QUESTION_SOURCE_BOUNDARY, messages[0]["content"])
