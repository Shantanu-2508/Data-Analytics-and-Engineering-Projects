import math
from datetime import datetime

from sources import REJECTED_COLUMNS


DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y")


def clean_text(value):
    """Convert a value to trimmed text, treating None as blank."""
    if value is None:
        return ""
    return str(value).strip()


def parse_date(text):
    """Parse one of the supported date formats into YYYY-MM-DD."""
    date_text = clean_text(text)

    for date_format in DATE_FORMATS:
        try:
            parsed_date = datetime.strptime(date_text, date_format)
        except ValueError:
            continue

        normalized_date = parsed_date.strftime(date_format)
        if normalized_date == date_text:
            return parsed_date.strftime("%Y-%m-%d")

    return None


def parse_quantity(text):
    """Return a positive whole-number quantity, or None when invalid."""
    quantity_text = clean_text(text)
    if not quantity_text.isdigit():
        return None

    try:
        quantity = int(quantity_text)
    except ValueError:
        return None

    if quantity <= 0:
        return None

    return quantity


def parse_price(text):
    """Return a positive finite price, or None when invalid."""
    try:
        price = float(clean_text(text))
    except (ValueError, OverflowError):
        return None

    if not math.isfinite(price) or price <= 0:
        return None

    return price


def clean_row(row):
    """Validate and normalize one raw order."""
    order_id = clean_text(row.get("order_id")).upper()
    store = clean_text(row.get("store"))
    date_text = clean_text(row.get("date"))
    product = clean_text(row.get("product")).title()
    quantity_text = clean_text(row.get("qty"))
    price_text = clean_text(row.get("price"))

    date = parse_date(date_text)
    quantity = parse_quantity(quantity_text)
    price = parse_price(price_text)
    reasons = []

    if not order_id:
        reasons.append("Missing order_id")
    if date is None:
        reasons.append("Invalid date")
    if not product:
        reasons.append("Missing product")
    if quantity is None:
        reasons.append("Invalid quantity")
    if price is None:
        reasons.append("Invalid price")

    if reasons:
        return None, reasons

    clean_row_data = {
        "order_id": order_id,
        "store": store,
        "date": date,
        "product": product,
        "qty": quantity,
        "price": price,
        "amount": round(quantity * price, 2),
    }
    return clean_row_data, []


def make_bad_row(row, reason):
    """Keep the submitted values and add a rejection reason."""
    bad_row = {}

    for column in REJECTED_COLUMNS:
        if column == "store":
            bad_row[column] = row.get(column, "")
        elif column == "reason":
            bad_row[column] = reason
        else:
            bad_row[column] = clean_text(row.get(column))

    return bad_row


def transform(raw_rows):
    """Separate normalized orders from invalid and duplicate records."""
    good_rows = []
    bad_rows = []
    seen_ids = set()

    for row in raw_rows:
        clean_row_data, reasons = clean_row(row)

        if reasons:
            bad_rows.append(make_bad_row(row, "; ".join(reasons)))
            continue

        order_id = clean_row_data["order_id"]
        if order_id in seen_ids:
            bad_rows.append(
                make_bad_row(row, "Duplicate order_id in this run")
            )
            continue

        seen_ids.add(order_id)
        good_rows.append(clean_row_data)

    return good_rows, bad_rows
