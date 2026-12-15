from django import template

from apps.processes.services.historical_assessment_metadata import (
    historical_personality_score_groups,
)

register = template.Library()
register.filter("historical_personality_score_groups", historical_personality_score_groups)
