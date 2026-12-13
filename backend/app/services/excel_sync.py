from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    APPLICATION_STATUSES,
    AIMatchResult,
    DuplicateJobRecord,
    JobPosting,
    MonitoringLog,
    SystemSetting,
)


WORKSHEET_NAMES = [
    "Dashboard",
    "All Jobs",
    "Profile 01 Matches",
    "Profile 02 Matches",
    "LinkedIn Public Jobs",
    "Naukri Public Jobs",
    "Other Job Portals",
    "Company Career Jobs",
    "Duplicate Jobs",
    "Search History",
]

HEADER_FILL = PatternFill("solid", fgColor="1E293B")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=16, bold=True, color="0F172A")
KPI_LABEL_FILL = PatternFill("solid", fgColor="F1F5F9")
KPI_VAL_FONT = Font(name="Calibri", size=14, bold=True, color="6C5CE7")


def _style_table_sheet(
    ws,
    table_name: str,
    headers: list[str],
    rows: list[list],
    url_col_indices: list[int] | None = None,
):
    ws.append(headers)
    for col_i in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_i)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    for r in rows:
        ws.append(r)

    max_row = max(2, len(rows) + 1)
    if not rows:
        ws.append([""] * len(headers))

    max_col_letter = get_column_letter(len(headers))
    ref = f"A1:{max_col_letter}{max_row}"
    tab = Table(displayName=table_name, ref=ref)
    tab.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium9",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(tab)
    ws.freeze_panes = "A2"

    if url_col_indices and rows:
        for col_idx in url_col_indices:
            for r_idx in range(2, len(rows) + 2):
                c = ws.cell(row=r_idx, column=col_idx)
                val = str(c.value or "")
                if val.startswith("http"):
                    c.hyperlink = val
                    c.font = Font(color="2563EB", underline="single")

    for col_i in range(1, len(headers) + 1):
        letter = get_column_letter(col_i)
        max_len = len(str(headers[col_i - 1]))
        for r_idx in range(2, min(max_row + 1, 200)):
            val = str(ws.cell(row=r_idx, column=col_i).value or "")
            max_len = max(max_len, min(len(val), 48))
        ws.column_dimensions[letter].width = max(14, max_len + 4)


JOB_HEADERS = [
    "Job ID",                 # 1 (A)
    "Source Portal",          # 2 (B)
    "Job Title",              # 3 (C)
    "Company",                # 4 (D)
    "Location",               # 5 (E)
    "Target City",            # 6 (F)
    "Work Mode",              # 7 (G)
    "Experience Required",    # 8 (H)
    "Skills Required",        # 9 (I)
    "Salary (If Disclosed)",  # 10 (J)
    "Job Description Excerpt",# 11 (K)
    "Profile 01 Score",       # 12 (L)
    "Profile 02 Score",       # 13 (M)
    "Best Match Score",       # 14 (N)
    "Job Relevance",          # 15 (O)
    "Profile Suitability",    # 16 (P)
    "Match Explanation",      # 17 (Q)
    "Tracking Status",        # 18 (R)
    "Posted Date",            # 19 (S)
    "Last Verified Date",     # 20 (T)
    "Original Job URL",       # 21 (U)
    "Direct Application URL", # 22 (V)
]


def _classify_portal_bucket(job: JobPosting) -> str:
    src = (job.source or "").lower()
    domain = urlparse(job.original_url or "").netloc.lower()
    if src == "linkedin" or "linkedin.com" in domain:
        return "LinkedIn Public Jobs"
    if src == "naukri" or "naukri.com" in domain:
        return "Naukri Public Jobs"
    if src in ("company careers",) or any(
        d in domain for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com", "workday")
    ):
        return "Company Career Jobs"
    if src in ("foundit", "indeed", "instahyre", "cutshort", "wellfound", "hirist", "glassdoor") or any(
        d in domain for d in ("foundit.", "indeed.", "instahyre.", "cutshort.", "wellfound.", "hirist.", "glassdoor.")
    ):
        return "Other Job Portals"
    return "Company Career Jobs"


def _format_job_row(job: JobPosting, match: AIMatchResult | None) -> list:
    return [
        job.job_id,
        job.source,
        job.title,
        job.company,
        job.location,
        job.normalized_city,
        job.work_arrangement,
        job.experience_required,
        job.required_skills or "[]",
        job.salary_text or "Not disclosed",
        (job.description or "")[:500],
        match.profile_01_score if match else "",
        match.profile_02_score if match else "",
        match.best_score if match else "",
        match.classification if match else "Pending Analysis",
        match.recommended_profile if match else "",
        match.reasoning if match else "",
        job.status,
        job.posted_date or "Not disclosed",
        (job.last_checked_at or job.discovered_at).strftime("%Y-%m-%d %H:%M")
        if (job.last_checked_at or job.discovered_at)
        else "",
        job.original_url,
        job.apply_url or job.original_url,
    ]


def _apply_job_sheet_formatting(ws) -> None:
    status_dv = DataValidation(type="list", formula1=f'"{",".join(APPLICATION_STATUSES)}"', allow_blank=True)
    ws.add_data_validation(status_dv)
    status_dv.add("R2:R2000")

    ws.conditional_formatting.add(
        "N2:N2000",
        ColorScaleRule(
            start_type="num", start_value=50, start_color="FCA5A5",
            mid_type="num", mid_value=75, mid_color="FDE68A",
            end_type="num", end_value=95, end_color="86EFAC",
        ),
    )
    ws.conditional_formatting.add(
        "O2:O2000",
        CellIsRule(operator="equal", formula=['"Excellent Match"'], fill=PatternFill("solid", fgColor="DCFCE7")),
    )
    ws.conditional_formatting.add(
        "O2:O2000",
        CellIsRule(operator="equal", formula=['"Strong Match"'], fill=PatternFill("solid", fgColor="E0E7FF")),
    )
    ws.conditional_formatting.add(
        "O2:O2000",
        CellIsRule(operator="equal", formula=['"Do Not Recommend"'], fill=PatternFill("solid", fgColor="FEE2E2")),
    )


def build_workbook(db: Session) -> Workbook:
    wb = Workbook()
    default_ws = wb.active
    sheets = {}
    for idx, name in enumerate(WORKSHEET_NAMES):
        ws = default_ws if idx == 0 else wb.create_sheet(title=name)
        ws.title = name
        sheets[name] = ws

    jobs = db.query(JobPosting).order_by(JobPosting.discovered_at.desc()).all()
    matches = {m.job_id: m for m in db.query(AIMatchResult).all()}
    duplicates = db.query(DuplicateJobRecord).order_by(DuplicateJobRecord.detected_at.desc()).limit(500).all()
    logs = db.query(MonitoringLog).order_by(MonitoringLog.created_at.desc()).limit(500).all()

    # 2. All Jobs
    all_job_rows = [_format_job_row(j, matches.get(j.job_id)) for j in jobs]
    _style_table_sheet(sheets["All Jobs"], "TblAllJobs", JOB_HEADERS, all_job_rows, url_col_indices=[21, 22])
    _apply_job_sheet_formatting(sheets["All Jobs"])

    # 3. Profile 01 Matches (UI/UX & Product Designer)
    p1_rows = [
        _format_job_row(j, matches.get(j.job_id))
        for j in jobs
        if (matches.get(j.job_id) and (matches[j.job_id].recommended_profile == "PROFILE_01" or matches[j.job_id].profile_01_score >= 70))
    ]
    _style_table_sheet(sheets["Profile 01 Matches"], "TblProfile01", JOB_HEADERS, p1_rows, url_col_indices=[21, 22])
    _apply_job_sheet_formatting(sheets["Profile 01 Matches"])

    # 4. Profile 02 Matches (AI Product Designer)
    p2_rows = [
        _format_job_row(j, matches.get(j.job_id))
        for j in jobs
        if (matches.get(j.job_id) and (matches[j.job_id].recommended_profile == "PROFILE_02" or matches[j.job_id].profile_02_score >= 70))
    ]
    _style_table_sheet(sheets["Profile 02 Matches"], "TblProfile02", JOB_HEADERS, p2_rows, url_col_indices=[21, 22])
    _apply_job_sheet_formatting(sheets["Profile 02 Matches"])

    # 5-8. Portal Category Sheets
    portal_sheets = {
        "LinkedIn Public Jobs": "TblLinkedInPublic",
        "Naukri Public Jobs": "TblNaukriPublic",
        "Other Job Portals": "TblOtherPortals",
        "Company Career Jobs": "TblCompanyCareers",
    }
    bucket_counts = {k: 0 for k in portal_sheets}
    for sheet_name, tbl_name in portal_sheets.items():
        bucket_jobs = [j for j in jobs if _classify_portal_bucket(j) == sheet_name]
        bucket_counts[sheet_name] = len(bucket_jobs)
        rows = [_format_job_row(j, matches.get(j.job_id)) for j in bucket_jobs]
        _style_table_sheet(sheets[sheet_name], tbl_name, JOB_HEADERS, rows, url_col_indices=[21, 22])
        _apply_job_sheet_formatting(sheets[sheet_name])

    # 9. Duplicate Jobs
    dup_headers = [
        "Detected At (UTC)", "Matched Job ID", "Source", "Job Title", "Company",
        "Location", "Duplicate Reason", "Original Job URL", "Direct Application URL",
    ]
    dup_rows = [
        [
            d.detected_at.strftime("%Y-%m-%d %H:%M:%S") if d.detected_at else "",
            d.matched_job_id or "",
            d.source,
            d.title,
            d.company,
            d.location,
            d.duplicate_reason,
            d.original_url,
            d.apply_url or d.original_url,
        ]
        for d in duplicates
    ]
    _style_table_sheet(sheets["Duplicate Jobs"], "TblDuplicateJobs", dup_headers, dup_rows, url_col_indices=[8, 9])

    # 10. Search History
    hist_headers = [
        "Timestamp (UTC)", "Run ID", "Source", "Trigger", "Accessibility / Status",
        "Jobs Found", "New Jobs", "Duplicates Blocked", "Location Rejected", "Expired Jobs",
        "Duration (ms)", "Details",
    ]
    hist_rows = [
        [
            l.created_at.strftime("%Y-%m-%d %H:%M:%S") if l.created_at else "",
            l.run_id, l.source, l.trigger_type, l.status,
            l.jobs_found, l.new_jobs, l.duplicates_skipped, l.rejected_location,
            l.expired_jobs, l.duration_ms, l.message,
        ]
        for l in logs
    ]
    _style_table_sheet(sheets["Search History"], "TblSearchHistory", hist_headers, hist_rows)

    # 1. Dashboard Sheet (live Excel formulas)
    dash = sheets["Dashboard"]
    dash["A1"] = "Ramesh AI Job Search — Public Discovery & Match Tracker"
    dash["A1"].font = TITLE_FONT
    dash["A2"] = (
        f"Portfolio: {settings.candidate_portfolio} | Bangalore & Chennai ONLY | "
        f"Expected ₹{settings.expected_salary_lpa} | Mode: Public Discovery + Excel Only"
    )
    dash["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    dash["A4"] = "Metric"
    dash["B4"] = "Formula Value"
    dash["C4"] = "Category"
    for c_i in range(1, 4):
        cell = dash.cell(row=4, column=c_i)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT

    last_job_row = max(2, len(all_job_rows) + 1)
    last_p1_row = max(2, len(p1_rows) + 1)
    last_p2_row = max(2, len(p2_rows) + 1)
    last_li_row = max(2, bucket_counts["LinkedIn Public Jobs"] + 1)
    last_nk_row = max(2, bucket_counts["Naukri Public Jobs"] + 1)
    last_ot_row = max(2, bucket_counts["Other Job Portals"] + 1)
    last_co_row = max(2, bucket_counts["Company Career Jobs"] + 1)
    last_dup_row = max(2, len(dup_rows) + 1)
    last_hist_row = max(2, len(hist_rows) + 1)

    kpi_formulas = [
        ("Total Public Jobs Discovered", f"=COUNTA('All Jobs'!A2:A{last_job_row})", "Discovery"),
        ("Bangalore Opportunities", f"=COUNTIF('All Jobs'!F2:F{last_job_row}, \"Bangalore\")", "Location"),
        ("Chennai Opportunities", f"=COUNTIF('All Jobs'!F2:F{last_job_row}, \"Chennai\")", "Location"),
        ("Jobs Above 80% Match", f"=COUNTIF('All Jobs'!N2:N{last_job_row}, \">=80\")", "AI Matching"),
        ("Profile 01 Suitable Jobs", f"=COUNTA('Profile 01 Matches'!A2:A{last_p1_row})", "Profiles"),
        ("Profile 02 Suitable Jobs", f"=COUNTA('Profile 02 Matches'!A2:A{last_p2_row})", "Profiles"),
        ("LinkedIn Public Jobs", f"=COUNTA('LinkedIn Public Jobs'!A2:A{last_li_row})", "Portals"),
        ("Naukri Public Jobs", f"=COUNTA('Naukri Public Jobs'!A2:A{last_nk_row})", "Portals"),
        ("Other Job Portals", f"=COUNTA('Other Job Portals'!A2:A{last_ot_row})", "Portals"),
        ("Company Career Jobs", f"=COUNTA('Company Career Jobs'!A2:A{last_co_row})", "Portals"),
        ("Duplicates Blocked", f"=COUNTA('Duplicate Jobs'!A2:A{last_dup_row})", "Deduplication"),
        ("Search History Entries", f"=COUNTA('Search History'!A2:A{last_hist_row})", "Monitoring"),
    ]

    for idx, (label, formula, cat) in enumerate(kpi_formulas, start=5):
        c1 = dash.cell(row=idx, column=1, value=label)
        c2 = dash.cell(row=idx, column=2, value=formula)
        c3 = dash.cell(row=idx, column=3, value=cat)
        c1.fill = KPI_LABEL_FILL
        c1.font = Font(name="Calibri", size=11, bold=True)
        c2.font = KPI_VAL_FONT
        c2.alignment = Alignment(horizontal="right")
        c3.font = Font(name="Calibri", size=10, color="64748B")

    dash.column_dimensions["A"].width = 34
    dash.column_dimensions["B"].width = 18
    dash.column_dimensions["C"].width = 18

    return wb


def build_excel_workbook_bytes(db: Session) -> bytes:
    wb = build_workbook(db)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def sync_excel_workbook(db: Session) -> str:
    wb = build_workbook(db)
    out_path = Path(settings.excel_workbook_path)
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(out_path))
        dest = str(out_path)
    except Exception:
        dest = "Cloud Database Generated (Ephemeral FS Skipped)"

    now_iso = datetime.now(timezone.utc).isoformat()
    row = db.query(SystemSetting).filter(SystemSetting.key == "last_excel_synced_at").first()
    if not row:
        db.add(SystemSetting(key="last_excel_synced_at", value=now_iso, description="Last Excel sync timestamp"))
    else:
        row.value = now_iso
    db.commit()
    return dest
