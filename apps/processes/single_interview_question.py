"""Generate an alternative without resetting the saved assessment question set."""
import copy
import logging
import re
from difflib import SequenceMatcher

from apps.core.ai.question_refresh_context import question_refresh_context

from django.db import transaction
from django.http import JsonResponse

logger = logging.getLogger(__name__)


def regenerate_single_question(request, owner):
    from . import views
    from apps.core.ai import cognitive_questions, motivation_questions, personality_questions
    from . import personality_question_selection_policy as selection

    area = request.POST.get("area")
    modules = {
        "cognitive": (cognitive_questions, views.build_cognitive_results_for_ai_owner),
        "motivation": (motivation_questions, views.build_motivation_results_for_ai_owner),
        "personality": (personality_questions, views.build_personality_question_traits_for_ai_owner),
    }
    language = views.get_request_ai_language(request)
    sv = str(language).lower().startswith("sv")

    def error(swedish, english, status=409):
        return JsonResponse({"error": swedish if sv else english}, status=status)

    if area not in modules:
        return error("Ogiltigt testområde.", "Invalid assessment area.", 400)
    try:
        index = int(request.POST.get("index", ""))
    except (ValueError, TypeError):
        return error("Ogiltig fråga.", "Invalid question.", 400)

    field = f"ai_{area}_questions"
    status_field = field + "_status"
    original = copy.deepcopy(getattr(owner, field) or {})
    questions = original.get("questions") or []
    if not isinstance(questions, list) or not 0 <= index < len(questions):
        return error("Frågan finns inte längre.", "The question no longer exists.")
    if getattr(owner, status_field) != "completed":
        return error("Uppdatera hela testområdet först.", "Refresh the assessment area first.")
    if not views.ai_content_language_matches(owner, f"{area}_questions", language):
        return error("Uppdatera hela testområdet för att byta språk.", "Refresh the assessment area to change language.")
    old = views._normalise_combined_question(questions[index])
    if not old or old["question"] != request.POST.get("question"):
        return error("Frågan har ändrats. Ladda om sidan.", "The question changed. Reload the page.")

    module, build_results = modules[area]
    try:
        results = build_results(owner)
        if not results:
            return error("Testresultat saknas.", "Assessment results are missing.")
        if area == "personality":
            if selection._role_context(owner.process) is None:
                return error("Rollkontext saknas.", "Role context is missing.")
            project_selection = selection.get_project_personality_trait_selection(
                owner.process, language_code=language, generate=False,
            )
            effective = selection.map_project_traits_to_candidate_results(project_selection, results)
            if not project_selection or len(effective) != len(project_selection):
                return error("Uppdatera hela personlighetsområdet först.", "Refresh the personality area first.")
            owner.selected_personality_traits = effective

        # Use the same evidence, prompt, validation and language policies as the
        # established generator, but do not reset or save its temporary result.
        stream = getattr(module, f"stream_{area}_questions")
        apply_event = getattr(module, f"apply_{area}_questions_event")
        existing = [
            q for raw in questions
            if (q := views._normalise_combined_question(raw))
        ]
        # Include the other visible assessment areas to avoid repeated
        # interview scenarios across the candidate's question guide.
        all_existing = [
            q for section in views.build_combined_candidate_questions(owner)["sections"]
            for q in section["questions"]
        ]
        reference = all_existing or existing

        def tokens(text):
            return re.findall(r"\w+", text.casefold())

        def similarity(left, right):
            a, b = tokens(left), tokens(right)
            if not a or not b:
                return 0.0
            aa, bb = set(a), set(b)
            overlap = len(aa & bb) / len(aa | bb)
            sequence = SequenceMatcher(None, a, b, autojunk=False).ratio()
            return (sequence + overlap) / 2

        alternatives = []
        source_attr = "_question_source_" + area + "_questions"
        fallback = []
        # Retry once with the same explicit diversity guidance if the model
        # produces only close paraphrases or invalid focus labels.
        for attempt in range(2):
            result = getattr(module, f"create_empty_{area}_questions")(owner, language_code=language)
            with question_refresh_context(old, reference, attempt=attempt):
                for event in stream(owner=owner, language_code=language, **{f"{area}_results": results}):
                    if event.get("type") == "error":
                        raise ValueError("Question generation failed")
                    result = apply_event(result, event)

            snapshot = getattr(owner, source_attr, None)
            for raw in result.get("questions") or []:
                q = views._normalise_combined_question(raw)
                if not q or not isinstance(raw, dict):
                    continue
                if not q["why"] or not q["listen_for"]:
                    continue
                # A replacement is a complete new card, not a text-only edit.
                # Never accept unchanged guidance, even on
                # the fallback path. Keep the original card if none qualify.
                if any(
                    old[key] and (
                        tokens(q[key]) == tokens(old[key])
                    )
                    for key in ("why", "listen_for")
                ):
                    continue
                if area == "personality" and set(q["traits"]) != set(old["traits"]):
                    continue
                score = max(
                    (similarity(q["question"], previous["question"]) for previous in reference),
                    default=0.0,
                )
                # Exact normalized duplicates are never valid replacements.
                if any(tokens(q["question"]) == tokens(previous["question"]) for previous in reference):
                    continue
                if score >= 0.90:
                    continue
                guidance_score = max(similarity(q[key], old[key]) for key in ("why", "listen_for"))
                rank = score * 0.7 + guidance_score * 0.3
                fallback.append((rank, raw, snapshot))
                if score < 0.72 and guidance_score < 0.90:
                    alternatives.append((rank, raw, snapshot))
            if alternatives:
                break

        if not alternatives:
            alternatives = fallback
        if not alternatives:
            return error("Ingen tillräckligt varierad fråga med ny vägledning hittades. Originalfrågan har behållits.", "No sufficiently different question with new guidance was found. The original question was kept.", 422)
        _, replacement, replacement_sources = min(alternatives, key=lambda item: item[0])

        # A concurrent update must not overwrite a newer set. Only the JSON
        # question field is written; notes, status and set metadata are retained.
        with transaction.atomic():
            locked = type(owner).objects.select_for_update().get(pk=owner.pk)
            if getattr(locked, field) != original or getattr(locked, status_field) != "completed":
                return error("Frågorna har ändrats. Ladda om sidan.", "Questions have changed. Reload the page.")
            updated = copy.deepcopy(original)
            updated["questions"][index] = replacement
            snapshots = updated.get("_question_sources")
            if not isinstance(snapshots, list) or len(snapshots) != len(questions):
                snapshots = [None] * len(questions)
            snapshots[index] = replacement_sources
            updated["_question_sources"] = snapshots
            setattr(locked, field, updated)
            locked.save(update_fields=[field])
        return JsonResponse({"ok": True})
    except Exception:
        logger.exception("Single interview question generation failed")
        return error("Frågan kunde inte uppdateras. Försök igen.", "The question could not be updated. Try again.", 503)
