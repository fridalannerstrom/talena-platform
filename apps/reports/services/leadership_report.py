"""Build a candidate-specific Leadership Report from SOVA scores."""
from __future__ import annotations

import json
import math
import re
from html import escape
from functools import lru_cache
from pathlib import Path


_DATA_FILE = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "leadership_report.json"
)

# SOVA returns these competencies in English even when Talena is Swedish.
_SOURCE_NAMES = {
    "creates_the_vision": ("Creates the Vision", "Skapar visionen", "Skapar visioner"),
    "generates_solutions": ("Generates Solutions",),
    "builds_alliances": ("Builds Alliances",),
    "embraces_diversity": ("Embraces Diversity",),
    "nurtures_talent": ("Nurtures Talent",),
    "leads_by_example": ("Leads by Example", "Leads by Exapmle"),
    "clarifies_expectations": ("Clarifies Expectations",),
    "drives_momentum": ("Drives Momentum",),
}


@lru_cache(maxsize=1)
def _load_leadership_report_data() -> dict:
    with _DATA_FILE.open("r", encoding="utf-8") as source:
        return json.load(source)


def _name_key(value: str | None) -> str:
    value = (value or "").strip().casefold().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_")


def _parse_score(item: dict) -> float | None:
    # STIVE is SOVA's native 1–5 leadership preference score.
    raw_score = item.get("stive")
    if raw_score is None:
        raw_score = item.get("stive_rounded")
    if raw_score is None and str(item.get("category") or "").strip().lower() == "leadership":
        scale = str(item.get("scale") or "").strip().lower().replace("-", "_")
        if scale in {"one_to_five", "1_to_5", "1 to 5"}:
            raw_score = item.get("score")

    try:
        score = float(raw_score)
    except (TypeError, ValueError):
        return None
    if not 1 <= score <= 5:
        return None
    return score


def _display_score(score: float, language: str) -> str:
    rendered = str(score)
    if rendered.endswith(".0"):
        rendered = rendered[:-2]
    if language == "sv":
        rendered = rendered.replace(".", ",")
        return f"Poäng {rendered}"
    return f"Score {rendered}"


def _clean_display_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def _structure_leadership_introduction(body: str | None, language: str) -> dict:
    """Restore meaningful paragraphs from hard-wrapped approved Sova copy.

    The source library contains manual line wraps from its original report.
    Treat them as whitespace, but preserve the paragraph and quadrant
    boundaries so the user can read the same words in a calmer layout.
    """
    language = "sv" if language == "sv" else "en"
    section_heading = (
        "TQs ledarskapsmodell" if language == "sv"
        else "The Sova Leadership Model"
    )
    paragraph_starts = (
        (
            "Modellen har utvecklats",
            "Dina resultat har beräknats",
            "Vår ledarskapsmodell",
            "I modellen finns",
        ) if language == "sv" else (
            "The model has been developed",
            "Your results have been calculated",
            "The Sova Leadership model is split",
            "Within the model",
        )
    )
    sections = {
        "paragraphs": [],
        "model_heading": "",
        "model_paragraphs": [],
        "quadrants": [],
    }
    active_lines: list[str] = []
    part = "paragraphs"

    def flush() -> None:
        nonlocal active_lines
        if not active_lines:
            return
        content = " ".join(active_lines)
        if part == "quadrants":
            title, separator, description = content.partition(": ")
            if separator:
                sections["quadrants"].append({
                    "title": title.removeprefix("• ").strip(),
                    "description": description.strip(),
                })
            else:
                sections["model_paragraphs"].append(content)
        else:
            sections[part].append(content)
        active_lines = []

    for raw_line in (body or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line == section_heading:
            flush()
            sections["model_heading"] = line
            part = "model_paragraphs"
        elif line.startswith("• "):
            flush()
            part = "quadrants"
            active_lines.append(line)
        elif line.startswith(paragraph_starts):
            flush()
            if part != "quadrants":
                active_lines.append(line)
            else:
                part = "model_paragraphs"
                active_lines.append(line)
        else:
            active_lines.append(line)
    flush()
    return sections


def _split_reflection_questions(value: str | None) -> list[str]:
    pieces = re.split(r"(?:^|\n)\s*•\s*", (value or "").strip())
    return [_clean_display_text(piece) for piece in pieces if _clean_display_text(piece)]


def _wrap_svg_label(value: str, limit: int = 16) -> list[str]:
    words = value.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > limit:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


_LEADERSHIP_CHART_LABEL_LINES = {
    "skapar samarbetsformer": ["Skapar", "samarbetsformer"],
    "bejakar mångfald": ["Bejakar", "mångfald"],
    "föregår med gott exempel": ["Föregår med", "gott exempel"],
    "klargör förväntningar": ["Klargör", "förväntningar"],
    "främjar drivkraft": ["Främjar", "drivkraft"],
}


def _build_leadership_chart_svg(
    content: dict,
    scores_by_key: dict,
    language: str,
    *,
    source_keys: list[str] | None = None,
    svg_id_prefix: str = "leadership-wheel",
    svg_extra_class: str = "",
    sova_quadrant_layout: bool = False,
    chart_radius: float = 245,
    prominent_quadrant_separators: bool = False,
    team_style_quadrant_labels: bool = False,
    team_style_pie_slices: bool = False,
    team_summary_chart: bool = False,
) -> str:
    """Render an eight-style role profile from SOVA 1–5 scores.

    Team reports can use filled radial sectors; leadership retains the rounded
    petal chart. The SVG is generated server-side, with no score conversion.
    """
    width, height = 900, 780
    cx, cy, radius = 450, 390, chart_radius
    source_keys = list(source_keys) if source_keys is not None else list(_SOURCE_NAMES)
    quadrant_colors = ("#ef978f", "#dbada7", "#a0baae", "#d9bc90")
    team_score_colors = ("#b85c52", "#9c5d58", "#567563", "#8c6b36")
    # Both Team and Leadership follow SOVA's four compass quadrants.
    # The same angle offset rotates tracks, petals, values and labels together.
    angle_offset = -45 if sova_quadrant_layout else 0
    plot_radius = radius * 0.56 if team_summary_chart else radius
    label_band_inner = plot_radius + 7 if team_summary_chart else None
    label_band_outer = radius - 14 if team_summary_chart else None

    def point(distance: float, angle: float) -> tuple[float, float]:
        radians = math.radians(angle)
        return cx + distance * math.cos(radians), cy + distance * math.sin(radians)

    def fmt(value: float) -> str:
        return f"{value:.2f}".rstrip("0").rstrip(".")

    def radial_sector(start_angle: float, end_angle: float, sector_radius: float) -> str:
        """Straight radial sector used only for faint full-scale guides."""
        start_x, start_y = point(sector_radius, start_angle)
        end_x, end_y = point(sector_radius, end_angle)
        return (
            f"M {cx} {cy} L {fmt(start_x)} {fmt(start_y)} "
            f"A {fmt(sector_radius)} {fmt(sector_radius)} 0 0 1 "
            f"{fmt(end_x)} {fmt(end_y)} Z"
        )

    def annular_sector(
        start_angle: float,
        end_angle: float,
        outer_radius: float,
        inner_radius: float,
    ) -> str:
        """Create one arc-shaped segment of the outer style-label ring."""
        outer_start = point(outer_radius, start_angle)
        outer_end = point(outer_radius, end_angle)
        inner_end = point(inner_radius, end_angle)
        inner_start = point(inner_radius, start_angle)
        return (
            f"M {fmt(outer_start[0])} {fmt(outer_start[1])} "
            f"A {fmt(outer_radius)} {fmt(outer_radius)} 0 0 1 "
            f"{fmt(outer_end[0])} {fmt(outer_end[1])} "
            f"L {fmt(inner_end[0])} {fmt(inner_end[1])} "
            f"A {fmt(inner_radius)} {fmt(inner_radius)} 0 0 0 "
            f"{fmt(inner_start[0])} {fmt(inner_start[1])} Z"
        )

    def petal_path(
        index: int,
        sector_radius: float,
        *,
        gap_degrees: float = 2.5,
        shoulder_inset: float = 16.0,
        corner_radius: float = 15.0,
    ) -> str:
        """Round a sector's outer corners and leave a small radial gap."""
        start_angle = -135 + angle_offset + index * 45 + gap_degrees
        end_angle = -90 + angle_offset + index * 45 - gap_degrees
        shoulder_radius = max(22.0, sector_radius - shoulder_inset)
        corner_angle = min(10.0, math.degrees(corner_radius / sector_radius))

        shoulder_start = point(shoulder_radius, start_angle)
        tip_start = point(sector_radius, start_angle)
        arc_start = point(sector_radius, start_angle + corner_angle)
        arc_end = point(sector_radius, end_angle - corner_angle)
        tip_end = point(sector_radius, end_angle)
        shoulder_end = point(shoulder_radius, end_angle)

        return (
            f"M {cx} {cy} "
            f"L {fmt(shoulder_start[0])} {fmt(shoulder_start[1])} "
            f"Q {fmt(tip_start[0])} {fmt(tip_start[1])} "
            f"{fmt(arc_start[0])} {fmt(arc_start[1])} "
            f"A {fmt(sector_radius)} {fmt(sector_radius)} 0 0 1 "
            f"{fmt(arc_end[0])} {fmt(arc_end[1])} "
            f"Q {fmt(tip_end[0])} {fmt(tip_end[1])} "
            f"{fmt(shoulder_end[0])} {fmt(shoulder_end[1])} Z"
        )

    parts = [
        f'<svg class="leadership-report__wheel{(" " + svg_extra_class) if svg_extra_class else ""}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="{svg_id_prefix}-title {svg_id_prefix}-desc" '
        f'xmlns="http://www.w3.org/2000/svg">',
        f'<title id="{svg_id_prefix}-title">{escape(content["chart_intro"]["title"])}</title>',
        f'<desc id="{svg_id_prefix}-desc">{escape(content["chart_intro"]["body"]).replace(chr(10), " ")}</desc>',
    ]

    flattened = [
        (quadrant_index, competency)
        for quadrant_index, quadrant in enumerate(content["quadrants"])
        for competency in quadrant["competencies"]
    ]

    # Pale guide sectors retain the full extent of the 1–5 scale, even when
    # a person's individual preferences are lower. The actual scores are
    # represented by the opaque foreground sectors further below.
    for index, (quadrant_index, _competency) in enumerate(flattened[:8]):
        angle_start = -135 + angle_offset + index * 45
        track_opacity = "0.08" if team_summary_chart else "0.045"
        parts.append(
            f'<path class="leadership-wheel__track" '
            f'd="{radial_sector(angle_start, angle_start + 45, plot_radius)}" '
            f'fill="{quadrant_colors[quadrant_index]}" fill-opacity="{track_opacity}"/>'
        )

    if team_summary_chart:
        # Use a separate, lightly tinted outer ring for the eight style names.
        for index, (quadrant_index, _competency) in enumerate(flattened[:8]):
            angle_start = -135 + angle_offset + index * 45 + 0.7
            angle_end = -90 + angle_offset + index * 45 - 0.7
            parts.append(
                f'<path class="team-summary-wheel__label-sector" '
                f'd="{annular_sector(angle_start, angle_end, label_band_outer, label_band_inner)}" '
                f'fill="{quadrant_colors[quadrant_index]}" fill-opacity="0.32" '
                'stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/>'
            )

        # A stronger four-part edge identifies the larger team quadrants.
        for quadrant_index in range(4):
            angle_start = -135 + angle_offset + quadrant_index * 90 + 0.55
            angle_end = -45 + angle_offset + quadrant_index * 90 - 0.55
            parts.append(
                f'<path class="team-summary-wheel__quadrant-edge" '
                f'd="{annular_sector(angle_start, angle_end, radius, label_band_outer)}" '
                f'fill="{quadrant_colors[quadrant_index]}"/>'
            )

    if not team_style_pie_slices:
        for level in range(1, 6):
            ring_radius = radius * level / 5
            parts.append(
                f'<circle cx="{cx}" cy="{cy}" r="{fmt(ring_radius)}" '
                f'fill="none" stroke="#e5e4e3" stroke-width="1.15"/>'
            )
            # Keep the five scale values on the top spoke.
            label_x, label_y = point(ring_radius, -90)
            parts.append(
                f'<text class="leadership-wheel__ring-label" x="{fmt(label_x)}" '
                f'y="{fmt(label_y - 1)}" text-anchor="middle">{level}</text>'
            )

    # Four radial boundaries distinguish areas without heavy spokes crossing
    # the score petals. Team reports use a clearer neutral line treatment.
    separator_color = "#786b63" if prominent_quadrant_separators else "#aaa8a8"
    separator_opacity = "0.84" if prominent_quadrant_separators else "0.28"
    separator_width = "2.1" if prominent_quadrant_separators else "1.2"
    if not team_style_pie_slices:
        for boundary in range(4):
            angle = -135 + angle_offset + boundary * 90
            x, y = point(radius, angle)
            parts.append(
                f'<line x1="{cx}" y1="{cy}" x2="{fmt(x)}" y2="{fmt(y)}" '
                f'stroke="{separator_color}" stroke-opacity="{separator_opacity}" '
                f'stroke-width="{separator_width}"/>'
            )

    for index, (quadrant_index, competency) in enumerate(flattened[:8]):
        result = scores_by_key.get(source_keys[index])
        if result is None:
            continue
        _score, rounded_score = result
        sector_radius = plot_radius * rounded_score / 5
        if team_summary_chart:
            sector_path = petal_path(
                index,
                sector_radius,
                gap_degrees=3.5,
                shoulder_inset=14.0,
                corner_radius=14.0,
            )
        elif team_style_pie_slices:
            sector_path = petal_path(
                index,
                sector_radius,
                gap_degrees=3.25,
                shoulder_inset=18.0,
                corner_radius=18.0,
            )
        else:
            sector_path = petal_path(index, sector_radius)
        petal_stroke = "none" if team_summary_chart else "#fff"
        petal_stroke_width = (
            "0" if team_summary_chart
            else ("1.1" if team_style_pie_slices else "2.2")
        )
        petal_class = (
            "leadership-wheel__petal team-summary-wheel__score-sector"
            if team_summary_chart else "leadership-wheel__petal"
        )
        parts.append(
            f'<path class="{petal_class}" '
            f'd="{sector_path}" '
            f'fill="{quadrant_colors[quadrant_index]}" '
            f'stroke="{petal_stroke}" stroke-width="{petal_stroke_width}" '
            f'stroke-linejoin="round"/>'
        )

    if team_style_pie_slices:
        # Draw the five score rings and four role boundaries over the filled
        # sectors so the 1–5 steps remain visible inside the results.
        for level in range(1, 6):
            ring_radius = plot_radius * level / 5
            parts.append(
                f'<circle class="leadership-wheel__scale-ring" cx="{cx}" cy="{cy}" r="{fmt(ring_radius)}" '
                'fill="none" stroke="#a99e97" stroke-opacity="0.78" '
                'stroke-width="1.25"/>'
            )
            label_x, label_y = point(ring_radius, -90)
            parts.append(
                f'<text class="leadership-wheel__ring-label" x="{fmt(label_x)}" '
                f'y="{fmt(label_y - 1)}" text-anchor="middle" '
                'stroke="#fff" stroke-width="3" paint-order="stroke">'
                f'{level}</text>'
            )
        for boundary in range(8):
            angle = -135 + angle_offset + boundary * 45
            x, y = point(radius, angle)
            line_width = separator_width if boundary % 2 == 0 else "1.0"
            parts.append(
                f'<line x1="{cx}" y1="{cy}" x2="{fmt(x)}" y2="{fmt(y)}" '
                f'stroke="{separator_color}" stroke-opacity="{separator_opacity}" '
                f'stroke-width="{line_width}"/>'
            )

    # The center is a quiet hub, as in the Team report. It covers the sharp
    # starts of the petals, but never obscures score numbers.
    parts.append(
        f'<circle class="leadership-wheel__hub" cx="{cx}" cy="{cy}" '
        f'r="19" fill="#fff"/>'
    )

    for index, (_quadrant_index, _competency) in enumerate(flattened[:8]):
        result = scores_by_key.get(source_keys[index])
        if result is None:
            continue
        _score, rounded_score = result
        score_radius = plot_radius * rounded_score / 5
        score_x, score_y = point(
            max(34, score_radius * 0.66), -112.5 + angle_offset + index * 45
        )
        if team_summary_chart:
            badge_color = team_score_colors[index // 2]
            parts.append(
                f'<rect class="leadership-wheel__score-badge" '
                f'x="{fmt(score_x - 19)}" y="{fmt(score_y - 11)}" '
                'width="38" height="22" rx="11" '
                f'fill="#fff" stroke="{badge_color}" stroke-width="1.5"/>'
            )
            score_class = "leadership-wheel__score leadership-wheel__score--team-summary"
        else:
            score_class = "leadership-wheel__score"
        parts.append(
            f'<text class="{score_class}" x="{fmt(score_x)}" '
            f'y="{fmt(score_y)}" text-anchor="middle" '
            f'dominant-baseline="central">{rounded_score}</text>'
        )

    for index, (_quadrant_index, competency) in enumerate(flattened[:8]):
        angle = -112.5 + angle_offset + index * 45
        label_radius = (
            (label_band_inner + label_band_outer) / 2
            if team_summary_chart else radius + 39
        )
        label_x, label_y = point(label_radius, angle)
        cosine = math.cos(math.radians(angle))
        anchor = (
            "middle" if team_summary_chart
            else ("middle" if abs(cosine) < 0.26 else ("start" if cosine > 0 else "end"))
        )
        leadership_lines = _LEADERSHIP_CHART_LABEL_LINES.get(
            competency["title"].casefold()
        )
        if team_summary_chart and leadership_lines:
            lines = leadership_lines
        elif (
            team_summary_chart
            and competency["title"].casefold() == "sammanhållare"
        ):
            lines = ["Samman-", "hållare"]
        else:
            lines = _wrap_svg_label(competency["title"], limit=16)
        line_height = 17 if team_summary_chart else 14
        first_y = label_y - (len(lines) - 1) * line_height / 2
        parts.append(f'<text class="leadership-wheel__trait" text-anchor="{anchor}">')
        for line_index, line in enumerate(lines):
            parts.append(
                f'<tspan x="{fmt(label_x)}" y="{fmt(first_y + line_index * line_height)}">'
                f'{escape(line)}</tspan>'
            )
        parts.append("</text>")

    if team_summary_chart:
        # Bring the four area titles closer to the wheel while keeping them
        # clear of the style labels inside its outer ring.
        quadrant_positions = (
            (190, 120, "start"),
            (width - 190, 120, "end"),
            (width - 190, height - 80, "end"),
            (190, height - 80, "start"),
        )
    elif sova_quadrant_layout:
        # The four SOVA quadrants appear NW, NE, SE, SW respectively.
        bottom_label_y = height - 35 if team_style_quadrant_labels else height - 95
        quadrant_positions = (
            (70, 95, "start"),
            (width - 70, 95, "end"),
            (width - 70, bottom_label_y, "end"),
            (70, bottom_label_y, "start"),
        )
    else:
        quadrant_positions = (
            (cx, 45, "middle"),
            (width - 14, cy, "end"),
            (cx, height - 44, "middle"),
            (14, cy, "start"),
        )
    for index, quadrant in enumerate(content["quadrants"][:4]):
        x, y, anchor = quadrant_positions[index]
        parts.append(
            f'<text class="leadership-wheel__quadrant" '
            f'data-quadrant-index="{index}" x="{x}" y="{y}" '
            f'text-anchor="{anchor}" dominant-baseline="central">'
            f'{escape(quadrant["title"])}</text>'
        )

    if team_summary_chart:
        for index, (_quadrant_index, competency) in enumerate(flattened[:8]):
            result = scores_by_key.get(source_keys[index])
            if result is None:
                continue
            _score, plotted_score = result
            angle = -112.5 + angle_offset + index * 45
            tooltip_radius = max(43, plot_radius * plotted_score / 5 * 0.66)
            tooltip_x, tooltip_y = point(tooltip_radius, angle)
            angle_start = -135 + angle_offset + index * 45
            hit_path = radial_sector(angle_start, angle_start + 45, plot_radius)
            tooltip_label = f'{competency["title"]}: {fmt(_score)} / 5'
            tooltip_color = team_score_colors[index // 2]

            parts.append('<g class="team-summary-wheel__hover-item">')
            parts.append(
                f'<path class="team-summary-wheel__score-hit" d="{hit_path}" '
                'fill="#fff" fill-opacity="0" pointer-events="all" tabindex="0" '
                f'aria-label="{escape(tooltip_label)}"/>'
            )
            parts.append(
                '<g class="team-summary-wheel__score-tooltip" aria-hidden="true">'
                f'<rect x="{fmt(tooltip_x - 23)}" y="{fmt(tooltip_y - 14)}" '
                'width="46" height="28" rx="14" '
                f'fill="#fff" stroke="{tooltip_color}" stroke-width="1.5"/>'
                f'<text x="{fmt(tooltip_x)}" y="{fmt(tooltip_y)}" '
                'text-anchor="middle" dominant-baseline="central">'
                f'{fmt(_score)}</text>'
                '</g>'
            )
            parts.append('</g>')

    parts.append("</svg>")
    return "".join(parts)


def build_leadership_report_content(
    language_code: str | None = None,
    competencies: list[dict] | None = None,
) -> dict:
    """Return localized report copy matched to this candidate's actual scores."""
    language = (language_code or "en").lower().split("-", 1)[0]
    language = "sv" if language == "sv" else "en"
    content = _load_leadership_report_data()[language]

    source_key_by_name = {}
    for source_key, source_names in _SOURCE_NAMES.items():
        for source_name in source_names:
            source_key_by_name[_name_key(source_name)] = source_key

    report_competencies = [
        competency
        for quadrant in content["quadrants"]
        for competency in quadrant["competencies"]
    ]
    source_keys = list(_SOURCE_NAMES)
    for index, competency in enumerate(report_competencies):
        if index < len(source_keys):
            source_key_by_name[_name_key(competency["title"])] = source_keys[index]

    scores_by_key = {}
    for item in competencies or []:
        name_key = _name_key(item.get("competency") or item.get("name"))
        source_key = source_key_by_name.get(name_key)
        score = _parse_score(item)
        if source_key and score is not None:
            rounded_score = item.get("stive_rounded")
            try:
                rounded_score = int(round(float(rounded_score))) if rounded_score is not None else int(score + 0.5)
            except (TypeError, ValueError):
                rounded_score = int(score + 0.5)
            scores_by_key.setdefault(source_key, (score, max(1, min(5, rounded_score))))

    quadrants = []
    all_competencies = []
    slot_index = 0
    for quadrant in content["quadrants"]:
        rendered_quadrant = {**quadrant, "competencies": []}
        for competency in quadrant["competencies"]:
            source_key = source_keys[slot_index] if slot_index < len(source_keys) else None
            slot_index += 1
            score_result = scores_by_key.get(source_key) if source_key else None
            if score_result is None:
                continue
            score, rounded_score = score_result
            level_key = "low" if rounded_score == 1 else ("high" if rounded_score == 5 else "mid")
            level = next(
                item for item in competency["levels"]
                if item["key"] == level_key
            )
            rendered = {
                **competency,
                "score": score,
                "score_display": _display_score(float(rounded_score), language),
                "score_percent": rounded_score * 20,
                "score_rounded": rounded_score,
                "scale_segments": list(range(1, 6)),
                "definition_display": _clean_display_text(competency["definition"]),
                "interpretation_display": _clean_display_text(level["interpretation"]),
                "question_items": _split_reflection_questions(level["questions"]),
                "level": level,
                "interpretation": level["interpretation"],
                "questions": level["questions"],
            }
            rendered_quadrant["competencies"].append(rendered)
            all_competencies.append(rendered)

        quadrants.append(rendered_quadrant)

    return {
        **content,
        "quadrants": quadrants,
        "introduction_sections": _structure_leadership_introduction(
            content["introduction"]["body"], language
        ),
        "chart_svg": _build_leadership_chart_svg(
            content,
            scores_by_key,
            language,
            svg_extra_class="team-summary-wheel-svg",
            sova_quadrant_layout=True,
            chart_radius=289,
            prominent_quadrant_separators=True,
            team_style_quadrant_labels=True,
            team_style_pie_slices=True,
            team_summary_chart=True,
        ),
        "has_results": bool(all_competencies),
        "scores_count": len(all_competencies),
        "total_competencies": 8,
        "empty_title": "Inga ledarskapspoäng tillgängliga" if language == "sv"
            else "No leadership scores available",
        "empty_body": (
            "SOVA har ännu inte skickat resultat för kandidatens åtta ledarskapskompetenser."
            if language == "sv"
            else "SOVA has not provided results for this candidate's eight leadership competencies yet."
        ),
        "score_count_label": "av 8 poäng" if language == "sv" else "of 8 scores",
        "highest_scores_title": "Högsta resultat" if language == "sv" else "Highest results",
        "lowest_score_title": "Lägsta resultat" if language == "sv" else "Lowest result",
        "score_scale_label": "Poängskala 1–5" if language == "sv" else "Score scale 1–5",
        "guidance_title": "Praktisk vägledning" if language == "sv" else "Practical guidance",
        "interpretation_title": "Tolkning av resultatet" if language == "sv" else "Score interpretation",
        "reflection_title": "Frågor att reflektera över" if language == "sv" else "Questions to reflect on",
        "reflection_question_label": "Reflektionsfråga" if language == "sv" else "Reflection question",
        "least_preferred_label": "Minst föredragen" if language == "sv" else "Least preferred",
        "average_label": "Medel" if language == "sv" else "Average",
        "most_preferred_label": "Mest föredragen" if language == "sv" else "Most preferred",
    }
