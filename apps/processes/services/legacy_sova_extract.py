"""Read SOVA's two-header, multi-assessment dashboard extract."""
import pandas as pd

from apps.reports.libraries.personality.definitions import (
    TRAIT_AND_INDICATOR_PROFILE, TEAM_REPORT,
)


MOTIVATION_NAMES = (
    "Affiliation", "Customer Service", "Work-life Balance", "People Development",
    "Stability", "Authority", "Acquisition", "Autonomy", "Recognition",
    "Making a Difference", "Achievement", "Quality", "Learning", "Ethics",
    "Commercial Value", "Curiosity", "Creativity", "Enjoyment", "Variety", "Risk",
)


def is_legacy_sova_extract(file_obj):
    file_obj.seek(0)
    try:
        rows = pd.read_excel(file_obj, header=None, nrows=2, engine="openpyxl")
        if len(rows) < 2:
            return False
        first = {str(v).strip().casefold() for v in rows.iloc[0].dropna()}
        second = {str(v).strip().casefold() for v in rows.iloc[1].dropna()}
        return "email" in first and "ats id" in second and (
            "sova_pq_full_trait_profile_tq_nordics" in second
            or "tq_sova_pq_candidate_trait" in second
        )
    finally:
        file_obj.seek(0)


def _personality_names():
    names = []
    for definition in (TRAIT_AND_INDICATOR_PROFILE, TEAM_REPORT):
        for section in definition["sections"]:
            for trait in section["traits"]:
                names.append(trait["trait_name"])
                names.extend(trait["indicators"])
    names.extend(("Social Desirability", "Profile Spread", "Ratings Spread"))
    return {name.casefold(): name for name in names}


def parse_legacy_sova_extract(file_obj, personality_scale):
    """Return separate data frames, keeping the explicitly selected scale."""
    if personality_scale not in {"sten", "one_to_five"}:
        raise ValueError("Select the personality scale used in the SOVA extract.")
    file_obj.seek(0)
    try:
        sheet = pd.read_excel(file_obj, header=None, dtype=object, engine="openpyxl")
    finally:
        file_obj.seek(0)
    top = [str(v).strip() if pd.notna(v) else "" for v in sheet.iloc[0]]
    headers = [str(v).strip() if pd.notna(v) else "" for v in sheet.iloc[1]]
    if "Email" not in top:
        raise ValueError("The SOVA extract has no Email column.")
    metadata = {name: top.index(name) for name in
                ("Email", "Candidate ID", "Candidate Name", "Candidate Firstname",
                 "Candidate Surname", "Status") if name in top}
    aliases = {"Candidate Name": "Full Name", "Candidate Firstname": "First Name",
               "Candidate Surname": "Last Name"}
    starts = [i for i, h in enumerate(headers) if h == "ATS ID"]
    parts = []
    for start, end in zip(starts, starts[1:] + [len(headers)]):
        block = headers[start:end]
        folded = {h.casefold() for h in block}
        if "tq_sova_pq_candidate_trait" in folded:
            kind, scale, allowed = "personality", personality_scale, _personality_names()
        elif "tq_sova_mq_motivation_candidate_report" in folded:
            kind, scale = "motivation", "one_to_five"
            allowed = {n.casefold(): n for n in MOTIVATION_NAMES}
        else:
            kind = next((k for k in ("verbal", "numerical", "logical")
                         if k + " reasoning" in folded), None)
            if not kind or "percentile" not in folded:
                continue
            scale, allowed = "percentile", {"percentile": "Percentile"}
        selected = {}
        for col in range(start, end):
            name = allowed.get(headers[col].casefold())
            if name and name not in selected:
                selected[name] = col
        if not selected:
            continue
        frame = pd.DataFrame({
            aliases.get(name, name): sheet.iloc[2:, col].reset_index(drop=True)
            for name, col in metadata.items()
        })
        limit = 10 if scale == "sten" else 5
        for name, col in selected.items():
            values = pd.to_numeric(sheet.iloc[2:, col], errors="coerce").reset_index(drop=True)
            if scale != "percentile" and ((values < 1) | (values > limit)).any():
                raise ValueError(f"{kind}: values do not fit the selected scale.")
            if scale == "percentile" and ((values < 0) | (values > 100)).any():
                raise ValueError(f"{kind}: invalid percentile values.")
            frame[name] = values
        parts.append((kind, scale, frame))
    if not parts:
        raise ValueError("No supported assessment blocks were found.")
    return parts
