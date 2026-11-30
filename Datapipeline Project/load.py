import os
from pathlib import Path

from openpyxl import Workbook, load_workbook

from sources import (
    HISTORY_COLUMNS,
    REJECTED_COLUMNS,
    SALES_COLUMNS,
)


REQUIRED_SHEETS = ("Sales", "Rejected", "Summary", "Run_History")


def _ensure_sheet(workbook, sheet_name):
    if sheet_name in workbook.sheetnames:
        return workbook[sheet_name]

    if (
        sheet_name == "Sales"
        and len(workbook.sheetnames) == 1
        and workbook.active.title == "Sheet"
        and workbook.active.max_row == 1
        and workbook.active["A1"].value is None
    ):
        workbook.active.title = sheet_name
        return workbook.active

    return workbook.create_sheet(sheet_name)


def _ensure_header(sheet, columns):
    header = tuple(cell.value for cell in sheet[1])
    while header and header[-1] is None:
        header = header[:-1]

    if not header:
        for column_number, column_name in enumerate(columns, start=1):
            sheet.cell(
                row=1,
                column=column_number,
                value=column_name.capitalize(),
            )
        return

    normalized_header = tuple(
        str(value).lower() if value is not None else "" for value in header
    )
    if normalized_header != tuple(columns):
        raise ValueError(
            f"Unexpected header in {sheet.title}. "
            f"Expected {list(columns)}, found {list(header)}."
        )

    for column_number, column_name in enumerate(columns, start=1):
        sheet.cell(
            row=1,
            column=column_number,
            value=column_name.capitalize(),
        )


def _append_values(sheet, values):
    """Append data while keeping formula-like source text as plain text."""
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        if cell.data_type == "f":
            cell.data_type = "s"


def open_workbook(path):
    """Open the output workbook or create it with the four required sheets."""
    if os.path.exists(path):
        workbook = load_workbook(path)
    else:
        workbook = Workbook()
        workbook.active.title = "Sales"

    sales_sheet = _ensure_sheet(workbook, "Sales")
    rejected_sheet = _ensure_sheet(workbook, "Rejected")
    _ensure_sheet(workbook, "Summary")
    history_sheet = _ensure_sheet(workbook, "Run_History")

    _ensure_header(sales_sheet, SALES_COLUMNS)
    _ensure_header(rejected_sheet, REJECTED_COLUMNS)
    _ensure_header(history_sheet, HISTORY_COLUMNS)

    extra_sheets = [
        name for name in workbook.sheetnames if name not in REQUIRED_SHEETS
    ]
    for sheet_name in extra_sheets:
        sheet = workbook[sheet_name]
        is_blank = sheet.max_row == 1 and sheet["A1"].value is None
        if not is_blank:
            raise ValueError(
                f"Unexpected non-empty worksheet: {sheet_name}"
            )
        workbook.remove(sheet)

    return workbook


def existing_order_ids(sheet):
    """Return the stored order IDs, excluding the header and blank cells."""
    order_ids = set()
    for row in sheet.iter_rows(min_row=2, min_col=1, max_col=1, values_only=True):
        order_id = row[0]
        if order_id is not None and str(order_id).strip():
            order_ids.add(str(order_id))

    return order_ids


def rejected_key(values):
    """Normalize blank cells and values for rejected-row comparisons."""
    return tuple("" if value is None else str(value) for value in values)


def existing_rejected_keys(sheet):
    """Return comparison keys for all rejected rows already stored."""
    return {
        rejected_key(row)
        for row in sheet.iter_rows(min_row=2, values_only=True)
        if any(value is not None for value in row)
    }


def add_sales_rows(sheet, rows):
    """Append new orders and count existing IDs that were skipped."""
    order_ids = existing_order_ids(sheet)
    loaded = 0
    skipped = 0

    for row in rows:
        order_id = str(row["order_id"])
        if order_id in order_ids:
            skipped += 1
            continue

        _append_values(
            sheet,
            [row[column] for column in SALES_COLUMNS],
        )
        order_ids.add(order_id)
        loaded += 1

    return loaded, skipped


def add_rejected_rows(sheet, rows):
    """Append rejected rows only when their normalized key is new."""
    rejected_keys = existing_rejected_keys(sheet)

    for row in rows:
        values = [row[column] for column in REJECTED_COLUMNS]
        key = rejected_key(values)
        if key in rejected_keys:
            continue

        _append_values(sheet, values)
        rejected_keys.add(key)


def load(path, good_rows, bad_rows):
    """Load valid and rejected rows into the persistent workbook."""
    workbook = open_workbook(path)
    loaded, skipped = add_sales_rows(workbook["Sales"], good_rows)
    add_rejected_rows(workbook["Rejected"], bad_rows)
    return workbook, loaded, skipped


def save_workbook(workbook, path):
    """Save to a temporary file and replace the output after a full save."""
    output_path = Path(path)
    temporary_path = Path(f"{output_path}.tmp")

    try:
        workbook.save(temporary_path)
        os.replace(temporary_path, output_path)
    except Exception:
        try:
            temporary_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
