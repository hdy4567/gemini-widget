"""Local job application tracker (.xlsx) matching 취업활동_융합3기.XLSX."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

DEFAULT_XLSX = Path(__file__).with_name("job_applications.xlsx")

HEADERS = [
    "",
    "검색일자",
    "1차면접",
    "회사",
    "위치",
    "연봉",
    "서류마감일",
    "연락여부",
    "면접1(시간)",
    "면접2(시간)",
    "결과발표일",
    "결과",
    "입사예정일",
    "업무(분야)",
    "채용공고 링크",
]

COL_WIDTHS = {
    "A": 12,
    "B": 12,
    "C": 14,
    "D": 22,
    "E": 34,
    "F": 20,
    "G": 18,
    "H": 10,
    "I": 24,
    "J": 14,
    "K": 12,
    "L": 10,
    "M": 12,
    "N": 32,
    "O": 48,
}

STATUS_OPTIONS = '"구인검색,서류지원,서류합격,1차면접,2차면접,최종합격,불합격,마감"'


def normalize_company(name: str) -> str:
    """Normalize company name for duplicate detection."""
    cleaned = re.sub(r"(\(주\)|㈜|주식회사|\s+)", "", name or "")
    return cleaned.lower()


def normalize_salary(value: str | None, default_to_policy: bool = True) -> str:
    """Never guess salary; fall back to '회사 내규' for new entries when missing."""
    text = (value or "").strip()
    if text:
        return text
    return "회사 내규" if default_to_policy else ""


def ensure_workbook(path: Path, reset: bool = False) -> openpyxl.Workbook:
    """Load existing workbook or create a styled one matching 취업활동_융합3기.XLSX."""
    if path.exists() and not reset:
        return openpyxl.load_workbook(path)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "지원현황"
    ws.append(HEADERS)

    header_fill = PatternFill(start_color="F2F4F8", end_color="F2F4F8", fill_type="solid")
    header_font = Font(bold=True)
    for col_idx in range(1, len(HEADERS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for col_letter, width in COL_WIDTHS.items():
        ws.column_dimensions[col_letter].width = width

    dv = DataValidation(type="list", formula1=STATUS_OPTIONS, allow_blank=True)
    ws.add_data_validation(dv)
    dv.add("C2:C200")

    ws.freeze_panes = "A2"
    return wb


def upsert_rows(
    path: Path,
    rows: list[dict[str, Any]],
    *,
    reset: bool = False,
    default_salary_policy: bool = True,
) -> tuple[int, int]:
    """Insert new company rows or update missing fields on existing rows."""
    wb = ensure_workbook(path, reset=reset)
    ws = wb.active

    existing_by_company: dict[str, int] = {}
    for row_idx in range(2, ws.max_row + 1):
        comp_val = ws.cell(row=row_idx, column=4).value
        if comp_val:
            existing_by_company[normalize_company(str(comp_val))] = row_idx

    added = 0
    updated = 0
    today_str = date.today().isoformat()

    for item in rows:
        company = (item.get("회사") or "").strip()
        if not company:
            continue

        key = normalize_company(company)
        record = [
            (item.get("상태") or "").strip(),
            (item.get("검색일자") if "검색일자" in item else today_str).strip(),
            (item.get("1차면접") or item.get("진행상태") or "구인검색").strip(),
            company,
            (item.get("위치") or "").strip(),
            normalize_salary(item.get("연봉"), default_to_policy=default_salary_policy),
            (item.get("서류마감일") or "").strip(),
            (item.get("연락여부") or "").strip(),
            (item.get("면접1(시간)") or "").strip(),
            (item.get("면접2(시간)") or "").strip(),
            (item.get("결과발표일") or "").strip(),
            (item.get("결과") or "").strip(),
            (item.get("입사예정일") or "").strip(),
            (item.get("업무(분야)") or "").strip(),
            (item.get("채용공고 링크") or item.get("공고링크") or "").strip(),
        ]

        if key in existing_by_company:
            r = existing_by_company[key]
            changed = False
            for col_idx, new_val in enumerate(record, start=1):
                cur_val = ws.cell(row=r, column=col_idx).value
                cur_str = str(cur_val).strip() if cur_val is not None else ""
                if new_val and (not cur_str or (col_idx == 6 and cur_str == "회사 내규" and new_val != "회사 내규")):
                    ws.cell(row=r, column=col_idx, value=new_val)
                    changed = True
            if changed:
                updated += 1
        else:
            ws.append(record)
            existing_by_company[key] = ws.max_row
            added += 1

    wb.save(path)
    return added, updated


def main() -> None:
    parser = argparse.ArgumentParser(description="Update local job_applications.xlsx")
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX, help="Target .xlsx path")
    parser.add_argument("--add-json", type=Path, required=True, help="JSON file containing list of job rows")
    parser.add_argument("--reset", action="store_true", help="Recreate workbook before inserting rows")
    parser.add_argument("--keep-blank-salary", action="store_true", help="Keep empty salary blank instead of '회사 내규'")
    args = parser.parse_args()

    data = json.loads(args.add_json.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("JSON root must be a list of objects")

    added, updated = upsert_rows(
        args.xlsx,
        data,
        reset=args.reset,
        default_salary_policy=not args.keep_blank_salary,
    )
    print(f"Saved {args.xlsx} (added={added}, updated={updated})")


if __name__ == "__main__":
    main()
