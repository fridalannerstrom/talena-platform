"""Read-only diagnostics for one historical process."""
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count

from apps.processes.models import HistoricalProcessCandidate, TestProcess
from apps.processes.services.historical_assessment_metadata import (
    resolve_historical_metadata,
)


class Command(BaseCommand):
    help = "Summarize imported historical SOVA results without changing data."

    def add_arguments(self, parser):
        parser.add_argument("--process-id", type=int, required=True)

    def handle(self, *args, **options):
        process_id = options["process_id"]
        if not TestProcess.objects.filter(pk=process_id, is_historical=True).exists():
            raise CommandError("Historical process not found.")

        candidates = HistoricalProcessCandidate.objects.filter(process_id=process_id)
        total = candidates.count()
        without_results = candidates.filter(assessment_results__isnull=True).count()
        counts = Counter()
        results = (
            candidates.values_list("pk", flat=True)
        )
        from apps.processes.models import HistoricalAssessmentResult

        for result in (
            HistoricalAssessmentResult.objects.filter(historical_candidate_id__in=results)
            .select_related("import_file")
            .annotate(score_count=Count("scores"))
            .iterator()
        ):
            assessment_type, scale = resolve_historical_metadata(result)
            counts["results"] += 1
            if not result.score_count:
                counts["without_scores"] += 1
            if result.assessment_type != assessment_type or result.scale != scale:
                counts["metadata_recovered"] += 1
            if assessment_type == "unknown" or scale == "unknown":
                counts["unresolved_metadata"] += 1
            counts[f"{assessment_type}/{scale}"] += 1

        self.stdout.write(f"Historical candidates: {total}")
        self.stdout.write(f"Candidates without results: {without_results}")
        for key in ("results", "without_scores", "metadata_recovered", "unresolved_metadata"):
            self.stdout.write(f"{key}: {counts.pop(key, 0)}")
        for key, count in sorted(counts.items()):
            self.stdout.write(f"{key}: {count}")
