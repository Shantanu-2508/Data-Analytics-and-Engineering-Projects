from datetime import datetime

from openpyxl.styles import Alignment

from sources import HISTORY_COLUMNS, REJECTED_COLUMNS, SALES_COLUMNS


def format_workbook(workbook):
    """Center workbook content and make its headings easier to read."""
    header_columns = {
        "Sales": SALES_COLUMNS,
        "Rejected": REJECTED_COLUMNS,
        "Run_History": HISTORY_COLUMNS,
    }
    centered = Alignment(horizontal="center", vertical="center")

    for sheet_name, columns in header_columns.items():
        sheet = workbook[sheet_name]
        for column_number, column_name in enumerate(columns, start=1):
            sheet.cell(
                row=1,
                column=column_number,
                value=column_name.capitalize(),
            )

    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.value is not None:
                    cell.alignment = centered

        for column_cells in sheet.columns:
            longest_value = max(
                (
                    len(str(cell.value))
                    for cell in column_cells
                    if cell.value is not None
                ),
                default=0,
            )
            if longest_value:
                sheet.column_dimensions[
                    column_cells[0].column_letter
                ].width = min(max(longest_value + 2, 12), 40)


def _write_value(sheet, row_number, column_number, value):
    cell = sheet.cell(row=row_number, column=column_number, value=value)
    if cell.data_type == "f":
        cell.data_type = "s"


def calculate_summary(sales_sheet):
    """Calculate revenue totals from every stored Sales row."""
    total_revenue = 0.0
    store_totals = {}
    product_totals = {}

    for row in sales_sheet.iter_rows(min_row=2, values_only=True):
        if not row or len(row) < 7:
            continue

        store = row[1]
        product = row[3]
        amount = row[6]
        if store is None or product is None or amount is None:
            continue

        amount = float(amount)
        total_revenue += amount
        store_totals[store] = store_totals.get(store, 0.0) + amount
        product_totals[product] = product_totals.get(product, 0.0) + amount

    total_revenue = round(total_revenue, 2)
    store_totals = {
        store: round(revenue, 2) for store, revenue in store_totals.items()
    }
    product_totals = {
        product: round(revenue, 2)
        for product, revenue in product_totals.items()
    }

    return total_revenue, store_totals, product_totals


def write_summary(workbook):
    """Rebuild the Summary sheet using all rows in Sales."""
    summary_sheet = workbook["Summary"]
    if summary_sheet.max_row:
        summary_sheet.delete_rows(1, summary_sheet.max_row)

    total_revenue, store_totals, product_totals = calculate_summary(
        workbook["Sales"]
    )

    _write_value(summary_sheet, 1, 1, "Total revenue")
    _write_value(summary_sheet, 1, 2, total_revenue)

    row_number = 3
    _write_value(summary_sheet, row_number, 1, "Store")
    _write_value(summary_sheet, row_number, 2, "Revenue")
    row_number += 1

    for store, revenue in sorted(
        store_totals.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        _write_value(summary_sheet, row_number, 1, store)
        _write_value(summary_sheet, row_number, 2, revenue)
        row_number += 1

    row_number += 1
    _write_value(summary_sheet, row_number, 1, "Product")
    _write_value(summary_sheet, row_number, 2, "Revenue")
    row_number += 1

    for product, revenue in sorted(
        product_totals.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        _write_value(summary_sheet, row_number, 1, product)
        _write_value(summary_sheet, row_number, 2, revenue)
        row_number += 1


def get_status(failed_sources):
    """Return the run status from the failed-source list."""
    if failed_sources:
        return "PARTIAL"
    return "SUCCESS"


def add_run_history(workbook, stats):
    """Append one execution record to Run_History."""
    failed_sources = ", ".join(stats["failed_sources"])
    run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    values = {
        "run_time": run_time,
        "status": stats["status"],
        "rows_read": stats["rows_read"],
        "loaded": stats["loaded"],
        "rejected": stats["rejected"],
        "skipped": stats["skipped"],
        "failed_sources": failed_sources,
    }
    workbook["Run_History"].append(
        [values[column] for column in HISTORY_COLUMNS]
    )


def print_run_report(stats):
    """Print a clear summary of the current execution."""
    failed_sources = ", ".join(stats["failed_sources"]) or "None"

    print("=" * 50)
    print("  DATAPIPE RUN REPORT")
    print(f"  Status         : {stats['status']}")
    print(f"  Rows read      : {stats['rows_read']}")
    print(f"  Loaded         : {stats['loaded']}")
    print(f"  Rejected       : {stats['rejected']}")
    print(f"  Skipped        : {stats['skipped']}")
    print(f"  Failed sources : {failed_sources}")
    print("=" * 50)
