#!/usr/bin/env python3
"""Render education articles from templates, running every embedded example.

Project and indexer documentation: https://onchaindivers.com

A template lives in docs/articles/<path>.mdx and is rendered to
docs/pages/<path>.mdx. Prose is copied as is. A line of the form

    {sql example: examples/education/<dir>/<name>.sql}
    {python example: examples/research/<dir>/<name>.py | rows=10}

is replaced by: the example file copied 1:1 into a highlighted code block, a
link to the same file on GitHub, and the result the code returned when this
script ran it. An example that fails or returns no rows fails the build, so a
page can never show code that does not run or a result that code did not
produce.

Options, separated by `|`:
    pinned        the example reads fixed, historical data. It still runs on every
                  build, but the page always shows the committed snapshot, which a
                  run never overwrites; a run that returns different rows, no rows
                  or an error only prints a warning, because the same code produced
                  the snapshot and its data may have aged out. Until the first
                  snapshot exists, and after any code change, a failure fails the
                  build and a new snapshot is taken.
    rows=N        show at most N rows (the rest is counted in the caption).
    fold          show the result first and keep the code under a "Show the query" toggle.
    table=no      with a figure view: draw only the figure, without the table of rows.
    db=hl         run a SQL example on the Hyperliquid L4 database (ocd.hl_query).
    db=ink        run a SQL example on the EVM indexer (ocd.evm_query); addresses link to the Ink explorer.
    view=NAME     table (default), heatmap, pipe, cross, auctions, lines, flow or route (a figure drawn from the rows).
    key=value     passed to the view component (for example x=, y=, value=).

Examples live under examples/education/ or examples/research/. Each result is
also saved to the `results/` folder of that root, together with the
hash of the code that produced it. `--offline` renders from those snapshots
and refuses any snapshot whose code has changed since it was taken.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "docs" / "articles"
PAGES = ROOT / "docs" / "pages"
EXAMPLES = ROOT / "examples" / "education"
# Article examples live under one of these folders; each keeps its snapshots in `<root>/results/`.
EXAMPLE_ROOTS = (EXAMPLES, ROOT / "examples" / "research")
GITHUB = "https://github.com/web3engineering/on-chain-divers/blob/master"

sys.path.insert(0, str(EXAMPLES))
import ocd  # noqa: E402

DIRECTIVE = re.compile(r"^\{(sql|python) example:\s*([^|}\s]+)\s*((?:\|[^}]*)?)\}\s*$")
BASE58 = re.compile(r"^[1-9A-HJ-NP-Za-km-z]+$")
HL_ADDRESS = re.compile(r"^0x[0-9a-f]{40}$")
# db= values served by the EVM indexer, and where their addresses link to.
EVM_EXPLORERS = {"ink": "https://explorer.inkonchain.com/address/"}
PLAIN_INT_COLUMNS = re.compile(r"(^|_)(slot|idx|index|version|hop|bucket)$")


VIEWS = {"heatmap": "Heatmap", "pipe": "PipeDiagram", "cross": "CrossDiagram", "auctions": "AuctionTimeline", "lines": "LineChart", "flow": "FeeFlow", "route": "RouteDiagram"}


class ExampleError(RuntimeError):
    pass


def parse_options(raw: str) -> dict[str, str]:
    options: dict[str, str] = {}
    for part in raw.split("|"):
        part = part.strip()
        if not part:
            continue
        key, _, value = part.partition("=")
        options[key.strip()] = value.strip().strip('"') or "true"
    return options


def run_sql(path: Path, database: str | None = None) -> list[dict]:
    if database == "hl":
        return ocd.hl_query(path.read_text())
    if database in EVM_EXPLORERS:
        return ocd.evm_query(path.read_text())
    return ocd.query(path.read_text())


def run_python(path: Path) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "rows.json"
        env = dict(os.environ, OCD_RESULT_JSON=str(target), PYTHONPATH=str(EXAMPLES))
        done = subprocess.run(
            [sys.executable, str(path)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=3600
        )
        if done.returncode != 0:
            raise ExampleError(f"{path.name}: exited with {done.returncode}\n{done.stderr[-2000:]}")
        if not target.exists():
            raise ExampleError(f"{path.name}: did not call ocd.show(rows)")
        return json.loads(target.read_text())


def normalise(rows: list[dict]) -> tuple[list[str], list[list]]:
    columns = list(rows[0]) if rows else []
    plain = [[ocd._plain(row[c]) for c in columns] for row in rows]
    return columns, json.loads(json.dumps(plain, default=str))


def result_for(kind: str, relative: str, options: dict[str, str], offline: bool, reuse: bool) -> dict:
    source = ROOT / relative
    base = next((r for r in EXAMPLE_ROOTS if source.is_file() and r in source.resolve().parents), None)
    if base is None:
        raise ExampleError(f"{relative}: example must be a file under examples/education/ or examples/research/")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    snapshot_path = base / "results" / source.relative_to(base).with_suffix(".json")
    snapshot = json.loads(snapshot_path.read_text()) if snapshot_path.exists() else None
    fresh_snapshot = snapshot is not None and snapshot["sha256"] == digest
    pinned = "pinned" in options

    if offline or (reuse and fresh_snapshot):
        if not fresh_snapshot:
            raise ExampleError(f"{relative}: no snapshot for the current code; run without --offline")
        return dict(snapshot, from_snapshot=False)

    try:
        rows = run_sql(source, options.get("db")) if kind == "sql" else run_python(source)
    except Exception as error:  # noqa: BLE001 - any failure of an example fails the build
        if pinned and fresh_snapshot:
            # This exact code produced the committed snapshot, so the code is not what broke:
            # its historical data has aged out (a script then trips over an empty result).
            reason = str(error).strip().splitlines()[-1][:200]
            print(f"  warning: {relative}: could not run on today's data ({reason}); "
                  f"showing snapshot from {snapshot['ran_at']}")
            return dict(snapshot, from_snapshot=True)
        if isinstance(error, ExampleError):
            raise
        raise ExampleError(f"{relative}: {type(error).__name__}: {str(error)[:600]}") from None
    columns, plain = normalise(rows)
    if not plain:
        if pinned and fresh_snapshot:
            print(f"  {relative}: data aged out, showing snapshot from {snapshot['ran_at']}")
            return dict(snapshot, from_snapshot=True)
        raise ExampleError(f"{relative}: returned no rows")
    if pinned and fresh_snapshot:
        # A pinned example still runs on every build, so broken code fails it, but the committed
        # snapshot is what the page shows and it is never overwritten: a run that returns other
        # rows (e.g. ties in another order) only warns.
        if (snapshot["columns"], snapshot["rows"]) != (columns, plain):
            print(f"  warning: {relative}: result differs from the snapshot of {snapshot['ran_at']}; keeping the snapshot")
        return dict(snapshot, from_snapshot=False)
    result = {
        "example": relative,
        "sha256": digest,
        "ran_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "columns": columns,
        "rows": plain,
    }
    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(json.dumps(result, indent=1) + "\n")
    return dict(result, from_snapshot=False)


def escape(text: str) -> str:
    return html.escape(text, quote=False).replace("|", "&#124;").replace("{", "&#123;").replace("}", "&#125;")


def cell(value, column: str, explorer: str = "https://app.hyperliquid.xyz/explorer/address/") -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value) if PLAIN_INT_COLUMNS.search(column) else f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    if isinstance(value, list):
        return ", ".join(cell(item, column, explorer) for item in value)
    text = str(value).rstrip("\x00")
    if HL_ADDRESS.match(text):
        return f"[`{text[:6]}…{text[-4:]}`]({explorer}{text})"
    if BASE58.match(text):
        if 32 <= len(text) <= 44:
            return f"[`{text[:4]}…{text[-4:]}`](https://solscan.io/account/{text})"
        if 80 <= len(text) <= 90:
            return f"[`{text[:6]}…{text[-4:]}`](https://solscan.io/tx/{text}#balance_change)"
    if len(text) > 72:
        text = text[:70] + "…"
    return escape(text)


def table(columns: list[str], rows: list[list], explorer: str | None = None) -> str:
    numeric = [all(isinstance(r[i], (int, float)) and not isinstance(r[i], bool) for r in rows) for i in range(len(columns))]
    lines = [
        "| " + " | ".join(f"`{c}`" for c in columns) + " |",
        "| " + " | ".join("--:" if n else ":--" for n in numeric) + " |",
    ]
    for row in rows:
        link = {"explorer": explorer} if explorer else {}
        lines.append("| " + " | ".join(cell(v, c, **link) for v, c in zip(row, columns)) + " |")
    return "\n".join(lines)


def render_example(kind: str, relative: str, options: dict[str, str], result: dict) -> str:
    code = (ROOT / relative).read_text().rstrip("\n")
    columns, rows = result["columns"], result["rows"]
    limit = int(options.get("rows", 12))
    shown = rows[:limit]
    view = options.get("view", "table")
    meta = {
        "file": relative,
        "href": f"{GITHUB}/{relative}",
        "ranAt": result["ran_at"],
        "rowCount": len(rows),
        "shown": len(shown) if view == "table" else len(rows),
        "snapshot": bool(result["from_snapshot"]),
    }
    props = " ".join(f"{key}={{{json.dumps(value)}}}" for key, value in meta.items())
    fence = "````" if "```" in code else "```"
    code_block = [f"{fence}{'sql' if kind == 'sql' else 'python'}", code, fence, ""]
    fold = "fold" in options
    parts = [f"<Example {props}>", ""] + ([] if fold else code_block) + ["<ExampleResult>", ""]
    if view in VIEWS:
        records = [dict(zip(columns, row)) for row in rows]
        extra = " ".join(
            f"{key}={json.dumps(value)}" for key, value in options.items()
            if key not in ("view", "rows", "pinned", "db", "fold", "table")
        )
        component = VIEWS[view]
        parts += [f"<{component} data={{{json.dumps(records)}}} {extra} />", ""]
    if view != "heatmap" and not (view in VIEWS and options.get("table") == "no"):
        parts += [table(columns, shown, EVM_EXPLORERS.get(options.get("db", ""))), ""]
    parts += ["</ExampleResult>", ""]
    if fold:
        what = "query" if kind == "sql" else "script"
        lines = code.count("\n") + 1
        parts += ['<details className="oa-example__fold">', f"<summary>Show the {what} ({lines} lines)</summary>", ""]
        parts += code_block + ["</details>", ""]
    parts += ["</Example>"]
    return "\n".join(parts)


def render(template: Path, offline: bool, reuse: bool) -> Path:
    relative = template.relative_to(TEMPLATES)
    out_lines = []
    count = 0
    for line in template.read_text().splitlines():
        match = DIRECTIVE.match(line)
        if not match:
            if line.lstrip().startswith(("{sql example", "{python example")):
                raise ExampleError(f"{relative}: malformed example directive: {line}")
            out_lines.append(line)
            continue
        kind, example, raw_options = match.groups()
        options = parse_options(raw_options)
        print(f"  running {example}", flush=True)
        result = result_for(kind, example, options, offline, reuse)
        out_lines.append(render_example(kind, example, options, result))
        count += 1
    text = "\n".join(out_lines) + "\n"
    marker = f"{{/* Generated by scripts/render_articles.py from docs/articles/{relative}. Do not edit. */}}\n\n"
    if text.startswith("---\n"):
        end = text.index("\n---\n", 4) + 5
        text = text[:end] + "\n" + marker + text[end:].lstrip("\n")
    else:
        text = marker + text
    target = PAGES / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    print(f"rendered {relative}: {count} examples")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--offline", action="store_true", help="render from committed snapshots, no database")
    parser.add_argument("--reuse", action="store_true", help="skip examples whose snapshot matches the current code")
    parser.add_argument("--only", help="render only templates whose path contains this text")
    args = parser.parse_args()
    templates = sorted(p for p in TEMPLATES.rglob("*.mdx") if not args.only or args.only in str(p))
    if not templates:
        raise SystemExit("no article templates found")
    try:
        for template in templates:
            render(template, args.offline, args.reuse)
    except ExampleError as error:
        raise SystemExit(f"article example failed: {error}") from None


if __name__ == "__main__":
    main()
