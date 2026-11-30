import csv

import requests

from sources import API_TIMEOUT_SECONDS


def read_csv_source(source):
    """Read one store's CSV file and attach the store name to every row."""
    rows = []

    with open(source["path"], newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            row["store"] = source["store"]
            rows.append(row)

    return rows


def fetch_api_source(source):
    """Fetch one store's orders from its API."""
    response = requests.get(
        source["url"],
        timeout=API_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    try:
        payload = response.json()
    except ValueError as error:
        raise ValueError("API response is not valid JSON") from error

    if not isinstance(payload, dict) or not isinstance(payload.get("orders"), list):
        raise ValueError("API response must contain an 'orders' list")

    rows = []
    for order in payload["orders"]:
        if not isinstance(order, dict):
            raise ValueError("Every item in the API 'orders' list must be an object")

        row = order.copy()
        row["store"] = source["store"]
        rows.append(row)

    return rows


def extract_all(sources):
    """Read every configured source and continue when one source fails."""
    all_rows = []
    failed_sources = []

    for source in sources:
        store = source["store"]

        try:
            if source["type"] == "csv":
                rows = read_csv_source(source)
            elif source["type"] == "api":
                rows = fetch_api_source(source)
            else:
                raise ValueError(f"Unsupported source type: {source['type']}")
        except (
            FileNotFoundError,
            requests.exceptions.RequestException,
            ValueError,
        ) as error:
            failed_sources.append(store)
            print(f"{store}: FAILED ({error})")
            continue

        all_rows.extend(rows)
        print(f"{store}: {len(rows)} rows read")

    return all_rows, failed_sources
