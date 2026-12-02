"""Generate an alternative without resetting the saved assessment question set."""
import copy
import logging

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
        result = getattr(module, f"create_empty_{area}_questions")(owner, language_code=language)
        stream = getattr(module, f"stream_{area}_questions")
        apply_event = getattr(module, f"apply_{area}_questions_event")
        for event in stream(owner=owner, language_code=language, **{f"{area}_results": results}):
            if event.get("type") == "error":
                raise ValueError("Question generation failed")
            result = apply_event(result, event)

        def normalized_text(question):
            return " ".join(question["question"].casefold().split())

        existing_texts = {
            normalized_text(q)
            for raw in questions
            if (q := views._normalise_combined_question(raw))
        }
        alternatives = []
        for raw in result.get("questions") or []:
            q = views._normalise_combined_question(raw)
            if not q or not isinstance(raw, dict) or normalized_text(q) in existing_texts:
                continue
            if not q["why"] or not q["listen_for"]:
                continue
            if area == "personality" and set(q["traits"]) != set(old["traits"]):
                continue
            alternatives.append(raw)
        if not alternatives:
            return error("Ingen lämplig alternativ fråga hittades. Försök igen.", "No suitable alternative question was found. Try again.")
        replacement = alternatives[0]

        # A concurrent update must not overwrite a newer set. Only the JSON
        # question field is written; notes, status and set metadata are retained.
        with transaction.atomic():
            locked = type(owner).objects.select_for_update().get(pk=owner.pk)
            if getattr(locked, field) != original or getattr(locked, status_field) != "completed":
                return error("Frågorna har ändrats. Ladda om sidan.", "Questions have changed. Reload the page.")
            updated = copy.deepcopy(original)
            updated["questions"][index] = replacement
            setattr(locked, field, updated)
            locked.save(update_fields=[field])
        return JsonResponse({"ok": True})
    except Exception:
        logger.exception("Single interview question generation failed")
        return error("Frågan kunde inte uppdateras. Försök igen.", "The question could not be updated. Try again.", 503)
