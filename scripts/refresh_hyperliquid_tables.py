#!/usr/bin/env python3
"""Keep docs/pages/hyperliquid/tables.mdx in step with the live hl.* and binance.* databases.

The page is written by hand: its grouping, purposes, coverage notes and column
descriptions do not come from the database. This step refreshes only what the
database knows better (row counts, sizes, column types) and fails when the page
and the live schema disagree about which tables or columns exist, so a new
table or column cannot go undocumented.

Run by generate_table_docs.py; can also be run on its own.
"""

import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Set, Tuple

from clickhouse_accessors import HyperliquidResearchAccessor

SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent
PAGE = PROJECT_ROOT / "docs" / "pages" / "hyperliquid" / "tables.mdx"
ENV_PATH = PROJECT_ROOT / ".env"

DATABASES = ("hl", "binance")

# Live tables that are deliberately not published: ingestion bookkeeping and
# the materialized view that only feeds hl.fill_fees.
EXCLUDED: Set[str] = {
    "hl.fill_fees_mv",
    "hl.ingest_coverage",
    "binance.capture_stats",
}

SECTION_RE = re.compile(r"^### ((?:hl|binance)\.[A-Za-z0-9_]+)\s*$", re.M)
COLUMN_ROW_RE = re.compile(r"^\| `([^`]+)` \| `([^`]*)` \| (.*) \|\s*$")
UPDATED_RE = re.compile(r"^\*(?:Storage sizes reflect|Row counts and sizes)[^\n]*\*$", re.M)


class HyperliquidPageError(RuntimeError):
    """The page and the live schema disagree."""


def format_size(size_bytes: int) -> str:
    """Binary units with two decimals, as the page is written (10.66 GiB)."""
    value = float(size_bytes)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{int(value)} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TiB"


def load_live(accessor) -> Tuple[Dict[str, dict], Dict[str, List[Tuple[str, str]]]]:
    in_list = ", ".join(f"'{d}'" for d in DATABASES)
    tables = {
        f"{row['database']}.{row['name']}": row
        for row in accessor.query(
            "SELECT database, name, engine, total_rows, total_bytes "
            f"FROM system.tables WHERE database IN ({in_list})"
        )
    }
    columns: Dict[str, List[Tuple[str, str]]] = {}
    for row in accessor.query(
        "SELECT database, table, name, type FROM system.columns "
        f"WHERE database IN ({in_list}) ORDER BY database, table, position"
    ):
        columns.setdefault(f"{row['database']}.{row['table']}", []).append((row["name"], row["type"]))
    return tables, columns


def refresh_text(text: str, tables: Dict[str, dict], columns: Dict[str, List[Tuple[str, str]]], now: datetime) -> str:
    """Return the page with live numbers, or raise when page and schema disagree."""
    matches = list(SECTION_RE.finditer(text))
    page_tables = [m.group(1) for m in matches]
    problems: List[str] = []

    live = set(tables) - EXCLUDED
    for name in sorted(live - set(page_tables)):
        problems.append(f"live table not on the page: {name}")
    for name in sorted(set(page_tables) - set(tables)):
        problems.append(f"table on the page is missing from the database: {name}")

    head = text[: matches[0].start()] if matches else text
    out = [head]
    for i, match in enumerate(matches):
        name = match.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section = text[match.start():end]
        meta = tables.get(name)
        if meta is None:
            out.append(section)
            continue

        live_columns = columns.get(name, [])
        live_types = dict(live_columns)
        page_columns: List[str] = []
        lines = section.split("\n")
        for n, line in enumerate(lines):
            row = COLUMN_ROW_RE.match(line)
            if row:
                column = row.group(1)
                page_columns.append(column)
                if column in live_types:
                    column_type = live_types[column].replace("|", "\\|")
                    lines[n] = f"| `{column}` | `{column_type}` | {row.group(3)} |"
            elif line.startswith("| Engine |"):
                lines[n] = f"| Engine | {meta['engine']} |"
            elif line.startswith("| Rows |") and meta["total_rows"] is not None:
                lines[n] = f"| Rows | {meta['total_rows']:,} |"
            elif line.startswith("| Size |") and meta["total_bytes"] is not None:
                lines[n] = f"| Size | {format_size(meta['total_bytes'])} |"
        for column, _ in live_columns:
            if column not in page_columns:
                problems.append(f"{name}: live column not described: {column}")
        for column in page_columns:
            if column not in live_types:
                problems.append(f"{name}: described column is missing from the database: {column}")
        out.append("\n".join(lines))

    if problems:
        raise HyperliquidPageError("\n".join(problems))

    text = "".join(out)

    # Index tables at the top: | `hl.book_seeds` | Purpose | 10.66 GiB |
    def index_row(match: re.Match) -> str:
        meta = tables.get(match.group(1))
        if meta is None or meta["total_bytes"] is None:
            return match.group(0)
        return f"| `{match.group(1)}` | {match.group(2)} | {format_size(meta['total_bytes'])} |"

    text = re.sub(r"^\| `((?:hl|binance)\.[A-Za-z0-9_]+)` \| ([^|\n]*?) \| [^|\n]* \|$", index_row, text, flags=re.M)
    text = re.sub(r"^## Tables and views \(\d+\)$", f"## Tables and views ({len(page_tables)})", text, flags=re.M)
    stamp = f"*Row counts and sizes are read from the database at each site build; last updated {now.strftime('%Y-%m-%d %H:%M')} UTC.*"
    text, replaced = UPDATED_RE.subn(stamp, text, count=1)
    if not replaced:
        raise HyperliquidPageError("the 'last updated' line is missing from the page")
    return text


def refresh(env_path: Path = ENV_PATH, page: Path = PAGE) -> None:
    accessor = HyperliquidResearchAccessor(env_path=str(env_path))
    accessor.connect()
    try:
        tables, columns = load_live(accessor)
    finally:
        accessor.disconnect()
    if not tables:
        raise HyperliquidPageError("no tables visible in hl or binance")
    page.write_text(refresh_text(page.read_text(), tables, columns, datetime.now(timezone.utc)))


if __name__ == "__main__":
    try:
        refresh()
    except HyperliquidPageError as error:
        print("ERROR: Hyperliquid table page is out of step with the database:")
        for line in str(error).split("\n"):
            print(f"  {line}")
        sys.exit(1)
    print(f"Refreshed {PAGE}")
