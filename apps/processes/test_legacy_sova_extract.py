from io import BytesIO

import pandas as pd
from django.test import SimpleTestCase

from apps.processes.services.legacy_sova_extract import (
    is_legacy_sova_extract, parse_legacy_sova_extract,
)


class LegacySovaExtractTests(SimpleTestCase):
    def make_extract(self):
        data = [
            ["Candidate Name", "Email", "Candidate ID", None, None, None, None, None],
            [None, None, None, "ATS ID", "TQ_SOVA_PQ_CANDIDATE_TRAIT",
             "Adaptability", "Resilience", "Adaptability"],
            [None, None, None, None, None, None, None, None],
            ["Example Person", "example@example.test", 123, None, None, 3.2, 4.1, 2.8],
        ]
        stream = BytesIO()
        pd.DataFrame(data).to_excel(stream, header=False, index=False, engine="openpyxl")
        stream.seek(0)
        return stream

    def test_reads_second_header_and_preserves_first_named_score(self):
        stream = self.make_extract()
        self.assertTrue(is_legacy_sova_extract(stream))
        parts = parse_legacy_sova_extract(stream, "one_to_five")
        self.assertEqual(len(parts), 1)
        kind, scale, frame = parts[0]
        self.assertEqual((kind, scale), ("personality", "one_to_five"))
        self.assertEqual(frame.iloc[1]["Adaptability"], 3.2)
        self.assertEqual(frame.iloc[1]["Full Name"], "Example Person")

    def test_requires_explicit_personality_scale(self):
        with self.assertRaises(ValueError):
            parse_legacy_sova_extract(self.make_extract(), "")

    def test_rejects_scores_outside_selected_scale(self):
        stream = self.make_extract()
        data = pd.read_excel(stream, header=None)
        data.iloc[3, 5] = 8
        stream = BytesIO()
        data.to_excel(stream, header=False, index=False, engine="openpyxl")
        stream.seek(0)
        with self.assertRaises(ValueError):
            parse_legacy_sova_extract(stream, "one_to_five")
