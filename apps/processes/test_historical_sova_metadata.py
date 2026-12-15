from types import SimpleNamespace

from django.test import SimpleTestCase

from apps.processes.services.historical_assessment_metadata import (
    detect_assessment_type,
    detect_scale,
    is_metadata_column,
    historical_personality_score_groups,
    resolve_historical_metadata,
)
from apps.processes.services.candidate_profile import build_historical_candidate_profile


class HistoricalMetadataTests(SimpleTestCase):
    def test_sova_export_filename(self):
        filename = "tt-na-pq-mq_tq-personality_STEN_15-Dec-2026T1054GMT.xlsx"
        self.assertEqual(detect_assessment_type(filename), "personality")
        self.assertEqual(detect_scale(filename), "sten")

    def test_existing_result_recovers_missing_metadata(self):
        result = SimpleNamespace(
            assessment_type="unknown",
            scale="",
            import_file=SimpleNamespace(original_filename="personality_STEN.xlsx"),
        )
        self.assertEqual(resolve_historical_metadata(result), ("personality", "sten"))
        self.assertEqual(result.scale, "")

    def test_explicit_metadata_is_preserved(self):
        result = SimpleNamespace(
            assessment_type="motivation",
            scale="1-to-5",
            import_file=SimpleNamespace(original_filename="personality_STEN.xlsx"),
        )
        self.assertEqual(resolve_historical_metadata(result), ("motivation", "one_to_five"))

    def test_unknown_scale_is_not_guessed(self):
        result = SimpleNamespace(assessment_type="personality", scale="", import_file=None)
        self.assertEqual(resolve_historical_metadata(result), ("personality", "unknown"))

    def test_imported_profile_recovers_metadata_and_ignores_export_totals(self):
        class Results(list):
            def prefetch_related(self, *args):
                return self

            def all(self):
                return self

            def order_by(self, *args):
                return self

        scores = [
            SimpleNamespace(name="Analytical Thinking", score=8, percentile=None,
                            category="personality"),
            SimpleNamespace(name="Total Time Spent (s)", score=1500, percentile=None,
                            category="personality"),
        ]
        result = SimpleNamespace(
            assessment_type="unknown", scale="unknown",
            import_file=SimpleNamespace(original_filename="personality_STEN.xlsx"),
            scores=Results(scores),
        )
        profile = build_historical_candidate_profile(
            SimpleNamespace(assessment_results=Results([result]))
        )
        self.assertTrue(profile["has_any_results"])
        self.assertTrue(profile["has_personality_results"])
        self.assertEqual(len(profile["personality_competencies"]), 1)
        self.assertTrue(is_metadata_column(" Total Time Spent (s) "))

    def test_score_groups_preserve_export_values_only(self):
        scores = [
            SimpleNamespace(name="Teamwork", score=7),
            SimpleNamespace(name="Total Time Spent (s)", score=1500),
            SimpleNamespace(name="Sova Score", score=100),
            SimpleNamespace(name="Missing", score=None),
        ]
        result = SimpleNamespace(
            assessment_type="personality", scale="sten", import_file=None,
            scores=SimpleNamespace(all=lambda: scores),
        )
        self.assertEqual(
            historical_personality_score_groups([result]),
            [{"scale": "sten", "scores": [{"name": "Teamwork", "value": 7}]}],
        )
