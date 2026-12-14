from django.test import TestCase
from django.template.loader import render_to_string
from django.utils import timezone

from apps.accounts.models import Company, OrgUnit, User
from apps.processes.models import (
    Candidate,
    HistoricalAssessmentResult,
    HistoricalAssessmentScore,
    HistoricalProcessCandidate,
    TestInvitation,
    TestProcess,
)
from apps.teams.models import Team, TeamMembership
from apps.teams.team_report_views import build_team_style_statistics


class TeamReportTeamStyleDataTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Team style company")
        self.unit = OrgUnit.objects.create(
            company=self.company,
            name="Sweden",
            unit_code="SE-TEAM",
        )
        self.user = User.objects.create_user(
            username="team-style-owner",
            email="team-style-owner@example.com",
            password="test-password",
        )
        self.process = TestProcess.objects.create(
            name="Team style process",
            provider="sova",
            company=self.company,
            project_code="TEAM-STYLES",
            account_code="TEAM-ACCOUNT",
            org_unit=self.unit,
            created_by=self.user,
        )
        self.candidate = Candidate.objects.create(
            first_name="Live",
            last_name="Candidate",
            email="team-style-candidate@example.com",
        )
        self.team = Team.objects.create(
            company=self.company,
            org_unit=self.unit,
            created_by=self.user,
            name="Team style team",
        )
        TeamMembership.objects.create(
            team=self.team,
            candidate=self.candidate,
            source="manual",
        )

    def test_live_sova_team_styles_are_included_on_five_point_scale(self):
        TestInvitation.objects.create(
            process=self.process,
            candidate=self.candidate,
            status="completed",
            sova_activities=[
                {
                    "activity": "Personality Assessment",
                    "competencies": [
                        {"competency": "Connector", "stive": 4.4, "stive_rounded": 4},
                        {"competency": "Catalyst", "stive": 3.2, "stive_rounded": 3},
                        {"competency": "Director", "stive": 2.4, "stive_rounded": 2},
                        {"competency": "Energiser", "stive": 4.8, "stive_rounded": 5},
                        {"competency": "Architect", "stive": 2.8, "stive_rounded": 3},
                        {"competency": "Harmoniser", "stive": 3.7, "stive_rounded": 4},
                        {"competency": "Analyst", "stive": 1.9, "stive_rounded": 2},
                        {"competency": "Auditor", "stive": 2.2, "stive_rounded": 2},
                    ],
                }
            ],
        )

        stats = build_team_style_statistics(
            self.team,
            candidate_ids={self.candidate.id},
            process_ids=[self.process.id],
        )

        self.assertEqual(stats["members_with_scores"], 1)

        member_scores = {
            row["style"]: row
            for row in stats["member_profiles"][0]["scores"]
        }
        self.assertEqual(member_scores["Connector"]["score"], 4.4)
        self.assertEqual(member_scores["Connector"]["score_rounded"], 4)
        self.assertEqual(member_scores["Energiser"]["score_rounded"], 5)

        # Full individual content is the same builder used by the candidate sheet.
        member_profile = stats["member_profiles"][0]["profile"]
        self.assertTrue(member_profile["available"])
        self.assertEqual(len(member_profile["styles"]), 8)
        self.assertEqual(member_profile["chart"]["values"][0], 3)
        connector = next(
            style for style in member_profile["styles"]
            if style["key"] == "connector"
        )
        self.assertEqual(connector["raw_value"], 4.4)
        self.assertTrue(connector["contribution"])
        self.assertTrue(connector["build_trust"])
        self.assertTrue(connector["possible_overuse"])
        self.assertTrue(connector["avoid"])

        html = render_to_string(
            "customer/processes/partials/_team_styles.html",
            {
                "team_style_profile": member_profile,
                "team_style_embedded": True,
                "team_style_member_id": self.candidate.id,
            },
        )
        self.assertIn(f'teamStylePolarChart-{self.candidate.id}', html)
        self.assertIn('data-team-style-chart-item', html)
        self.assertIn('Practical guidance', html)
        self.assertNotIn('id="team-style-chart-labels"', html)

        connector_average = next(
            row
            for row in stats["average_rows"]
            if row["style"] == "Connector"
        )
        self.assertEqual(connector_average["average"], 4.4)
        self.assertEqual(connector_average["average_percent"], 88.0)

    def test_composite_chart_uses_true_extrema_and_individual_wheel_order(self):
        second = Candidate.objects.create(
            first_name="Second",
            last_name="Member",
            email="second-team-member@example.com",
        )
        TeamMembership.objects.create(
            team=self.team,
            candidate=second,
            source="manual",
        )
        TestInvitation.objects.create(
            process=self.process,
            candidate=self.candidate,
            status="completed",
            sova_activities=[{"competencies": [
                {"competency": "Catalyst", "stive": 3.2},
                {"competency": "Connector", "stive": 4.4},
                {"competency": "Director", "stive": 3.8},
            ]}],
        )
        TestInvitation.objects.create(
            process=self.process,
            candidate=second,
            status="completed",
            sova_activities=[{"competencies": [
                {"competency": "Catalyst", "stive": 2.4},
                {"competency": "Connector", "stive": 1.6},
                {"competency": "Director", "stive": 4.8},
            ]}],
        )

        stats = build_team_style_statistics(
            self.team,
            candidate_ids={self.candidate.id, second.id},
            process_ids=[self.process.id],
        )

        self.assertEqual(stats["chart_labels"], [
            "Catalyst", "Director", "Energiser", "Architect",
            "Harmoniser", "Analyst", "Auditor", "Connector",
        ])
        self.assertEqual(stats["chart_average_values"][0], 2.8)
        self.assertEqual(stats["chart_min_values"][0], 2.4)
        self.assertEqual(stats["chart_max_values"][0], 3.2)
        self.assertEqual(stats["chart_average_values"][-1], 3.0)
        self.assertEqual(stats["chart_min_values"][-1], 1.6)
        self.assertEqual(stats["chart_max_values"][-1], 4.4)
        self.assertIsNone(stats["chart_min_values"][3])
        self.assertIsNone(stats["chart_max_values"][3])
        minimum_connector = next(
            row for row in stats["minimum_rows"]
            if row["style"] == "Connector"
        )
        self.assertEqual(minimum_connector["minimum"], 1.6)
        self.assertEqual(minimum_connector["count"], 2)
        connector_extremes = next(
            row for row in stats["most_least_rows"]
            if row["style"] == "Connector"
        )
        self.assertEqual(connector_extremes["least"][0]["name"], "Second Member")
        self.assertEqual(connector_extremes["most"][0]["name"], "Live Candidate")

    def test_preference_wheel_uses_each_members_top_and_bottom_styles(self):
        second = Candidate.objects.create(
            first_name="Second",
            last_name="Member",
            email="second-wheel-member@example.com",
        )
        TeamMembership.objects.create(
            team=self.team,
            candidate=second,
            source="manual",
        )
        first_scores = {
            "Connector": 2.1, "Catalyst": 5.0, "Director": 4.8,
            "Energiser": 3.1, "Architect": 2.8, "Harmoniser": 3.7,
            "Analyst": 1.9, "Auditor": 2.0,
        }
        second_scores = {
            "Connector": 2.2, "Catalyst": 4.8, "Director": 4.8,
            "Energiser": 4.8, "Architect": 3.0, "Harmoniser": 2.2,
            "Analyst": 1.5, "Auditor": 1.5,
        }
        for candidate, values in (
            (self.candidate, first_scores), (second, second_scores)
        ):
            TestInvitation.objects.create(
                process=self.process,
                candidate=candidate,
                status="completed",
                sova_activities=[{
                    "activity": "Personality Assessment",
                    "competencies": [
                        {"competency": style, "stive": score}
                        for style, score in values.items()
                    ],
                }],
            )

        stats = build_team_style_statistics(
            self.team,
            candidate_ids={self.candidate.id, second.id},
            process_ids=[self.process.id],
        )
        wheel = {row["style"]: row for row in stats["preference_wheel_rows"]}
        self.assertEqual(stats["preference_wheel_member_count"], 2)
        people = {
            row["name"]: row for row in stats["preference_wheel_people"]
        }
        self.assertEqual(set(people), {"Live Candidate", "Second Member"})
        self.assertEqual(
            {item["style"] for item in people["Live Candidate"]["most"]},
            {"Catalyst", "Director"},
        )
        self.assertEqual(
            {item["style"] for item in people["Live Candidate"]["least"]},
            {"Analyst", "Auditor"},
        )
        self.assertEqual(
            {item["style"] for item in people["Second Member"]["most"]},
            {"Catalyst", "Director", "Energiser"},
        )
        self.assertEqual(
            {item["style"] for item in people["Second Member"]["least"]},
            {"Analyst", "Auditor"},
        )
        self.assertEqual(
            [row["style"] for row in stats["preference_wheel_rows"]],
            stats["chart_labels"],
        )
        self.assertEqual(
            {p["name"] for p in wheel["Catalyst"]["most"]},
            {"Live Candidate", "Second Member"},
        )
        self.assertEqual(
            {p["name"] for p in wheel["Director"]["most"]},
            {"Live Candidate", "Second Member"},
        )
        self.assertEqual(
            {p["name"] for p in wheel["Energiser"]["most"]},
            {"Second Member"},
        )
        self.assertEqual(
            {p["name"] for p in wheel["Analyst"]["least"]},
            {"Live Candidate", "Second Member"},
        )
        self.assertEqual(
            {p["name"] for p in wheel["Auditor"]["least"]},
            {"Live Candidate", "Second Member"},
        )
        self.assertEqual(
            [p["score"] for p in wheel["Catalyst"]["most"]],
            [5.0, 4.8],
        )
        # A middle-ranked style must not be labelled "most" or "least".
        self.assertFalse(wheel["Architect"]["most"])
        self.assertFalse(wheel["Architect"]["least"])

    def test_historical_sten_team_style_is_normalised_to_five_point_scale(self):
        now = timezone.now()
        historical_candidate = HistoricalProcessCandidate.objects.create(
            process=self.process,
            candidate=self.candidate,
            status="completed",
            completed_at=now,
            sova_candidate_id="historical-team-style-candidate",
        )
        result = HistoricalAssessmentResult.objects.create(
            process=self.process,
            candidate=self.candidate,
            historical_candidate=historical_candidate,
            assessment_type="personality",
            scale="sten",
            sova_result_id="historical-team-style-result",
            status="completed",
            time_completed=now,
        )
        HistoricalAssessmentScore.objects.create(
            result=result,
            name="Connector",
            category="team_style",
            scale="sten",
            score=10,
        )

        stats = build_team_style_statistics(
            self.team,
            candidate_ids={self.candidate.id},
            process_ids=[self.process.id],
        )

        connector_score = next(
            row
            for row in stats["member_profiles"][0]["scores"]
            if row["style"] == "Connector"
        )
        self.assertEqual(connector_score["score"], 5.0)
        self.assertEqual(connector_score["percent"], 100.0)

    def test_results_outside_process_scope_are_not_used(self):
        TestInvitation.objects.create(
            process=self.process,
            candidate=self.candidate,
            status="completed",
            sova_activities=[
                {
                    "competencies": [
                        {"competency": "Connector", "stive": 5, "stive_rounded": 5}
                    ]
                }
            ],
        )

        stats = build_team_style_statistics(
            self.team,
            candidate_ids={self.candidate.id},
            process_ids=[],
        )

        self.assertEqual(stats["members_with_scores"], 0)
        self.assertFalse(stats["member_profiles"][0]["profile"]["available"])
