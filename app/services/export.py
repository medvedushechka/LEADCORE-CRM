from __future__ import annotations

import csv
from io import StringIO

from flask import Response


def csv_response(filename: str, rows: list[dict], fieldnames: list[str]) -> Response:
    buffer = StringIO()

    buffer.write("\ufeff")

    writer = csv.DictWriter(
        buffer,
        fieldnames=fieldnames,
        delimiter=";",
        extrasaction="ignore",
    )
    writer.writeheader()

    for row in rows:
        writer.writerow({key: sanitize_csv_cell(value) for key, value in row.items()})

    response = Response(
        buffer.getvalue(),
        mimetype="text/csv; charset=utf-8",
    )
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'

    return response

def sanitize_csv_cell(value):
    if value is None:
        return ""

    if not isinstance(value, str):
        return value

    stripped = value.lstrip()

    if stripped.startswith(("=", "+", "-", "@")):
        return "'" + value

    return value
