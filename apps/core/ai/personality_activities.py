"""Provide the same personality activity shape for live and imported results."""


def get_personality_activities(owner):
    if getattr(getattr(owner, "process", None), "is_historical", False):
        from apps.processes.services.candidate_profile import (
            build_historical_candidate_profile,
        )

        profile = build_historical_candidate_profile(owner)
        competencies = []
        for item in profile.get("personality_competencies") or []:
            competencies.append({
                "competency": item.get("competency") or item.get("name"),
                "sten": item.get("sten"),
                "sten_rounded": item.get("sten_rounded"),
                "percentile": item.get("percentile"),
            })
        for item in profile.get("team_style_scores") or []:
            competencies.append({
                "competency": item.get("competency") or item.get("name"),
                "sten": item.get("sten"),
                "sten_rounded": item.get("sten_rounded"),
                "stive": item.get("stive"),
                "stive_rounded": item.get("stive_rounded"),
                "percentile": item.get("percentile"),
            })
        return [{"activity": "Personality Assessment", "competencies": competencies}]

    payload = getattr(owner, "sova_payload", None) or {}
    activities = list(
        getattr(owner, "sova_activities", None) or payload.get("activities") or []
    )
    if not activities:
        for phase in payload.get("phases") or []:
            activities.extend(phase.get("activities") or [])
    return activities
