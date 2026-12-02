from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q, F, Value, CharField
from django.http import Http404
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from urllib.parse import urlencode

from apps.processes.services.access import get_accessible_processes_for_user
from .models import CandidateResultFeedback, CandidateTestExperienceFeedback, CandidateCommentRead


def comment_queries(user):
    processes, _ = get_accessible_processes_for_user(user, include_archived=True)
    base = dict(snapshot__process__in=processes, snapshot__invitation__removed_from_process_at__isnull=True)
    reflections = CandidateResultFeedback.objects.filter(**base).exclude(comment="").annotate(area=F("result_area"))
    experience = CandidateTestExperienceFeedback.objects.filter(**base).exclude(comment="").annotate(area=Value("experience", output_field=CharField()))
    return tuple(q.annotate(is_read=Exists(CandidateCommentRead.objects.filter(
        user=user, snapshot_id=OuterRef("snapshot_id"), area=OuterRef("area"),
        seen_updated_at__gte=OuterRef("updated_at"),
    ))) for q in (reflections, experience))


def unread_comment_count(user):
    return sum(q.filter(is_read=False).count() for q in comment_queries(user))


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def candidate_comments(request):
    queries = comment_queries(request.user)
    if request.method == "POST":
        if request.POST.get("action") not in {"read", "unread", "open", "select"}:
            raise Http404
        area = request.POST.get("area")
        if area not in {"personality", "skills", "motivation", "experience"}:
            raise Http404
        try:
            snapshot_id = int(request.POST.get("snapshot", ""))
        except (ValueError, TypeError):
            raise Http404
        if not 0 < snapshot_id < 2**63:
            raise Http404
        row = queries[area == "experience"].filter(snapshot_id=snapshot_id, area=area).select_related("snapshot").first()
        if row is None:
            raise Http404
        if request.POST.get("action") == "unread":
            CandidateCommentRead.objects.filter(user=request.user, snapshot_id=snapshot_id, area=area).delete()
        else:
            CandidateCommentRead.objects.update_or_create(
                user=request.user, snapshot_id=snapshot_id, area=area,
                defaults={"seen_updated_at": row.updated_at},
            )
        if request.POST.get("action") == "open":
            params = {"open_candidate": row.snapshot.candidate_id, "comment_area": area}
            return redirect(reverse("processes:process_detail", args=[row.snapshot.process_id]) + "?" + urlencode(params))
        return redirect(reverse("core:candidate_comments") + "?" + urlencode({
            "status": request.POST.get("status", "all"),
            "project": request.POST.get("project", ""),
            "q": request.POST.get("q", ""),
            "page": request.POST.get("page", "1"),
            "message": f"{snapshot_id}-{area}",
        }))

    total = sum(q.count() for q in queries)
    unread = sum(q.filter(is_read=False).count() for q in queries)
    status = "unread" if request.GET.get("status") == "unread" else "all"
    search = request.GET.get("q", "").strip()[:150]
    project = request.GET.get("project", "")
    if not project.isascii() or not project.isdecimal() or len(project) > 18:
        project = ""
    projects, _ = get_accessible_processes_for_user(request.user, include_archived=True)
    project_ids = queries[0].order_by().values_list("snapshot__process_id", flat=True).union(
        queries[1].order_by().values_list("snapshot__process_id", flat=True))
    project_options = projects.filter(pk__in=project_ids).order_by("name", "pk")
    fields = ("snapshot_id", "area", "comment", "updated_at", "is_read",
              "snapshot__candidate__first_name", "snapshot__candidate__last_name",
              "snapshot__process__name")
    selected = []
    detail_queries = []
    for query in queries:
        if project:
            query = query.filter(snapshot__process_id=project)
        for token in search.split():
            query = query.filter(Q(snapshot__candidate__first_name__icontains=token) |
                                 Q(snapshot__candidate__last_name__icontains=token) |
                                 Q(comment__icontains=token) | Q(snapshot__process__name__icontains=token))
        detail_queries.append(query)
        if status == "unread":
            query = query.filter(is_read=False)
        selected.append(query.order_by().values(*fields))
    combined = selected[0].union(selected[1], all=True).order_by("-updated_at", "-snapshot_id", "area")
    page = Paginator(combined, 20).get_page(request.GET.get("page"))
    sv = (get_language() or "").startswith("sv")
    labels = dict(personality="Personlighet", skills="Färdighet", motivation="Motivation", experience="Testupplevelse") if sv else dict(personality="Personality", skills="Skills", motivation="Motivation", experience="Test experience")
    def format_row(item):
        name = " ".join(filter(None, (item["snapshot__candidate__first_name"], item["snapshot__candidate__last_name"])))
        return dict(item, name=name, initials="".join(p[0] for p in name.split()[:2]).upper(),
                    project_name=item["snapshot__process__name"], label=labels.get(item["area"], item["area"]),
                    message_key=f'{item["snapshot_id"]}-{item["area"]}')

    rows = [format_row(item) for item in page.object_list]
    requested = request.GET.get("message", "")
    active = next((row for row in rows if row["message_key"] == requested), None)
    if active is None and status == "unread" and requested:
        # Keep the explicitly opened message visible even after it leaves the unread list.
        snapshot, _, area = requested.partition("-")
        if snapshot.isascii() and snapshot.isdecimal() and len(snapshot) <= 18 and area in labels:
            item = detail_queries[area == "experience"].filter(
                snapshot_id=int(snapshot), area=area
            ).values(*fields).first()
            if item:
                active = format_row(item)
    if active is None and rows:
        active = rows[0]
    return render(request, "customer/core/candidate_comments.html", {
        "active_message": active,
        "rows": rows, "page_obj": page, "total": total, "unread": unread,
        "status": status, "search": search, "project": project,
        "projects": project_options, "filters": urlencode({"status": status, "q": search, "project": project}),
    })
