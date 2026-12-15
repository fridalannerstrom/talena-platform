"""Historical candidate detail must initialize assessment keys before rendering."""
from django.test import TestCase
from django.contrib.auth import get_user_model

from apps.accounts.models import Company
from apps.processes.models import (
    Candidate, HistoricalAssessmentResult, HistoricalAssessmentScore,
    HistoricalProcessCandidate, TestProcess,
)
from apps.processes.views import build_historical_candidate_detail_context


class HistoricalCognitiveDetailTests(TestCase):
    def setUp(self):
        company = Company.objects.create(name="Synthetic historical company")
        user = get_user_model().objects.create_user(username="synthetic-history-test")
        self.process = TestProcess.objects.create(
            company=company, created_by=user, name="Synthetic historical process",
            account_code="synthetic", project_code="synthetic-history",
            is_historical=True,
        )
        candidate = Candidate.objects.create(
            first_name="Example", last_name="Candidate", email="example@example.test",
        )
        self.history = HistoricalProcessCandidate.objects.create(
            process=self.process, candidate=candidate, status="completed",
        )

    def add_result(self, kind, scale, name, score=None, percentile=None):
        result = HistoricalAssessmentResult.objects.create(
            process=self.process, candidate=self.history.candidate,
            historical_candidate=self.history, assessment_type=kind, scale=scale,
            status="COMPLETED",
        )
        HistoricalAssessmentScore.objects.create(
            result=result, name=name, category="ability" if kind == "logical" else kind,
            scale=scale, score=score, percentile=percentile,
        )

    def test_logical_result_renders_without_unbound_assessment_keys(self):
        self.add_result("logical", "percentile", "Percentile", percentile=42)
        context = build_historical_candidate_detail_context(self.process, self.history)
        self.assertIn("logical", context["assessment_keys_in_process"])
        self.assertTrue(context["has_completed_cognitive_results"])

    def test_motivation_and_logical_results_together(self):
        self.add_result("motivation", "one_to_five", "Autonomy", score=3.5)
        self.add_result("logical", "percentile", "Percentile", percentile=42)
        context = build_historical_candidate_detail_context(self.process, self.history)
        self.assertTrue(context["has_motivation_results"])
        self.assertTrue(context["has_completed_cognitive_results"])
        self.assertIn("logical", context["assessment_keys_in_process"])
