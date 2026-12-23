"""Small helpers shared by the education examples.

Keeps connection, retry and printing code out of the examples so that each
example file shows only the query and the logic that matters.

    PYTHONPATH=examples/education python3 examples/education/sol_flows/funding_pipe.py

Credentials are read from the `.env` file at the repository root
(CLICKHOUSE_HOST, CLICKHOUSE_PORT, CLICKHOUSE_USERNAME, CLICKHOUSE_PASSWORD).
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import tempfile
import time
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import clickhouse_connect
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
SOL = 1_000_000_000  # lamports in one SOL

_client = None


def _connect():
    env = dotenv_values(ROOT / ".env")
    return clickhouse_connect.get_client(
        host=env["CLICKHOUSE_HOST"],
        port=int(env.get("CLICKHOUSE_PORT") or 8123),
        username=env["CLICKHOUSE_USERNAME"],
        password=env["CLICKHOUSE_PASSWORD"],
        compress=False,
    )


def query(sql: str, parameters: dict[str, Any] | None = None, wait_s: int = 1800) -> list[dict]:
    """Run one read-only query and return rows as dictionaries.

    Read-only users may run one query at a time, so a busy slot (ClickHouse
    code 202) is retried until it frees up or `wait_s` seconds pass.
    """
    global _client
    deadline = time.time() + wait_s
    while True:
        try:
            if _client is None:
                _client = _connect()
            result = _client.query(
                sql,
                parameters=parameters,
                settings={"readonly": 1, "max_execution_time": 300},
            )
            return [dict(zip(result.column_names, row)) for row in result.result_rows]
        except Exception as error:  # noqa: BLE001 - retry only the busy-slot case
            busy = "TOO_MANY_SIMULTANEOUS_QUERIES" in str(error) or "Code: 202" in str(error)
            if not busy or time.time() > deadline:
                raise
            _client = None
            time.sleep(1)


# Hyperliquid L4 research database (tables hl.* and binance.*). Credentials in `.env`:
# HL_L4_CLICKHOUSE_HOST, HL_L4_CLICKHOUSE_PORT, HL_L4_CLICKHOUSE_USER, HL_L4_CLICKHOUSE_PASSWORD.
_hl_client = None


def hl_query(sql: str, parameters: dict[str, Any] | None = None) -> list[dict]:
    """Run one read-only query on the Hyperliquid L4 database and return rows as dictionaries.

    All times there are UTC. The big tables are sorted by coin (`hl.fills`, `hl.book_diffs`,
    `hl.l2_top20`) or by wallet (`hl.order_statuses`): always filter on that column and on time.
    """
    global _hl_client
    if _hl_client is None:
        env = dotenv_values(ROOT / ".env")
        _hl_client = clickhouse_connect.get_client(
            host=env["HL_L4_CLICKHOUSE_HOST"],
            port=int(env.get("HL_L4_CLICKHOUSE_PORT") or 8123),
            username=env["HL_L4_CLICKHOUSE_USER"],
            password=env["HL_L4_CLICKHOUSE_PASSWORD"],
            compress=False,
        )
    result = _hl_client.query(
        sql, parameters=parameters, settings={"readonly": 1, "max_execution_time": 300, "max_threads": 8}
    )
    return [dict(zip(result.column_names, row)) for row in result.result_rows]


# Public mainnet RPC: rate-limited, but it serves blocks and transactions from any slot.
# EVM indexer (databases ink, robinhood, bsc, arc). Credentials in `.env`:
# ROBINHOOD_CLICKHOUSE_URL (host:port), ROBINHOOD_CLICKHOUSE_USER, ROBINHOOD_CLICKHOUSE_PASSWORD.
_evm_client = None


def evm_query(sql: str, parameters: dict[str, Any] | None = None) -> list[dict]:
    """Run one read-only query on the EVM indexer and return rows as dictionaries.

    Name the database in the query (`ink.swaps`). Times are UTC. Token amounts are raw integers:
    divide by 10^decimals of the token.
    """
    global _evm_client
    if _evm_client is None:
        env = dotenv_values(ROOT / ".env")
        host, _, port = env["ROBINHOOD_CLICKHOUSE_URL"].partition(":")
        _evm_client = clickhouse_connect.get_client(
            host=host,
            port=int(port or 8123),
            username=env["ROBINHOOD_CLICKHOUSE_USER"],
            password=env["ROBINHOOD_CLICKHOUSE_PASSWORD"],
            compress=False,
        )
    result = _evm_client.query(sql, parameters=parameters, settings={"readonly": 1, "max_execution_time": 300})
    return [dict(zip(result.column_names, row)) for row in result.result_rows]


ARCHIVE_RPC_URL = "https://api.mainnet-beta.solana.com"


def rpc(method: str, params: list | None = None, url: str | None = None) -> Any:
    """Call one Solana JSON-RPC method and return its `result`.

    Uses RPC_URL from `.env`, which has no transaction history. Pass
    `url=ARCHIVE_RPC_URL` for blocks and transactions of past slots.
    """
    import urllib.request

    url = url or dotenv_values(ROOT / ".env")["RPC_URL"]
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode()
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        answer = json.load(response)
    if "error" in answer:
        raise RuntimeError(f"{method}: {answer['error']}")
    return answer["result"]


def sol_gains(signatures: list[str]) -> list[dict]:
    """For each transaction: its time and the accounts whose SOL balance went up, with the gain in lamports.

    Read from the public RPC one by one, slowly, because it limits requests. The answers
    are kept in the temp folder for six hours, so two examples that read the same
    transactions ask only once.
    """
    key = hashlib.sha256("".join(signatures).encode()).hexdigest()[:16]
    cache = Path(tempfile.gettempdir()) / f"ocd-sol-gains-{key}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < 6 * 3600:
        return json.loads(cache.read_text())
    out = []
    for signature in signatures:
        for attempt in range(10):
            try:
                tx = rpc("getTransaction", [signature, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}],
                         url=ARCHIVE_RPC_URL)
                if tx is None:  # some nodes behind the public RPC do not have the transaction
                    raise LookupError(signature)
                break
            except Exception:  # noqa: BLE001 - the public RPC answers 429 when asked too fast
                if attempt == 9:
                    raise
                time.sleep(3 + 3 * attempt)
        keys = [account["pubkey"] for account in tx["transaction"]["message"]["accountKeys"]]
        changes = zip(keys, tx["meta"]["preBalances"], tx["meta"]["postBalances"])
        out.append({"signature": signature, "time": tx["blockTime"],
                    "gains": {key: after - before for key, before, after in changes if after > before}})
        time.sleep(0.5)
    cache.write_text(json.dumps(out))
    return out


def leader_clients(snapshot: str | None = None) -> dict[str, list[str]]:
    """Validator identities grouped by block-building client, from gossip (`getClusterNodes`).

    BAM = AgaveBam and FireBAM, Harmonic = HarmonicAgave and HarmonicFiredancer,
    Jito = JitoLabs, Agave = plain Agave, Firedancer = Firedancer. A leader that is
    not in gossip at all is in none of the lists. This is the client each validator
    advertises now, so use it for recent slots. With `snapshot` (a JSON file saved
    from an earlier call) the groups are read from that file instead, so a query on
    a fixed past window gives the same answer on every run.
    """
    if snapshot:
        return json.loads((ROOT / snapshot).read_text())["groups"]
    names = {"AgaveBam": "BAM", "FireBAM": "BAM", "HarmonicAgave": "Harmonic", "HarmonicFiredancer": "Harmonic",
             "JitoLabs": "Jito", "Agave": "Agave", "Firedancer": "Firedancer"}
    groups: dict[str, list[str]] = {group: [] for group in dict.fromkeys(names.values())}
    for node in rpc("getClusterNodes"):
        group = names.get(node.get("clientId") or "")
        if group:
            groups[group].append(node["pubkey"])
    return groups


def validator_rhythm(t_from: str, t_to: str) -> dict[str, dict]:
    """How each leader released its transactions in [t_from, t_to), from our shred receive times.

    For every validator: slots it led, gaps between the starts of consecutive bursts in its
    slots, and how many of those gaps were 35-45 ms (the beat of a BAM leader, which runs an
    auction every 40 ms). Queried one hour at a time.
    """
    hours = query(f"SELECT arrayJoin(timeSlots({t_from}, toUInt32(dateDiff('second', {t_from}, {t_to})), 3600)) AS h")
    out: dict[str, dict] = {}
    for h in hours:
        start = f"toDateTime('{h['h']:%Y-%m-%d %H:%M:%S}', 'UTC')"
        rows = query(f"""
            WITH bursts AS ({bursts_sql(start, f"{start} + INTERVAL 1 HOUR")}),
                starts AS (SELECT slot, burst, min(ms) AS ms FROM bursts GROUP BY slot, burst),
                gaps AS (
                    SELECT slot, ms - lagInFrame(toNullable(ms), 1, NULL) OVER (PARTITION BY slot ORDER BY burst) AS gap
                    FROM starts
                )
            SELECT trim(BOTH '\\0' FROM toString(v.validator)) AS validator, uniqExact(g.slot) AS slots,
                count() AS gaps, countIf(g.gap BETWEEN 35 AND 45) AS on_grid
            FROM gaps AS g
            JOIN (SELECT slot, validator FROM solana_blocks
                  WHERE block_time >= {start} - INTERVAL 1 MINUTE AND block_time < {start} + INTERVAL 61 MINUTE) AS v
                ON v.slot = g.slot
            WHERE g.gap IS NOT NULL
            GROUP BY validator
        """)
        for r in rows:
            o = out.setdefault(r["validator"], {"slots": 0, "gaps": 0, "on_grid": 0})
            for k in o:
                o[k] += r[k]
    return out


def auction_validators(snapshot: str) -> list[str]:
    """Validators that run 40 ms auctions, as measured by validator_rhythm() and saved in `snapshot`:
    at least 8 slots led and at least half of their burst gaps 35-45 ms."""
    return json.loads((ROOT / snapshot).read_text())["validators"]


CLIENT_SQL = """multiIf(has({bam:Array(String)}, {v}), 'BAM',
            has({jito:Array(String)}, {v}), 'Jito',
            'other')"""


def client_of(column: str) -> str:
    """SQL expression naming the kind of the leader in `column`: BAM (a validator that runs 40 ms
    auctions, measured from shreds), Jito (Jito-Solana in gossip, no auctions) or other.
    Pass `client_params()` with the query."""
    return CLIENT_SQL.replace("{v}", column)


def client_params(gossip: str, auctions: str) -> dict[str, list[str]]:
    """Query parameters for `client_of()`: the gossip snapshot and the auction-validator snapshot."""
    bam = auction_validators(auctions)
    jito = [v for v in leader_clients(gossip)["Jito"] if v not in set(bam)]
    return {"bam": bam, "jito": jito}


def b58decode(text: str) -> bytes:
    """Decode a base58 string, such as instruction data in a JSON-RPC answer."""
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    number = 0
    for char in text:
        number = number * 58 + alphabet.index(char)
    zeros = len(text) - len(text.lstrip("1"))
    return b"\0" * zeros + number.to_bytes((number.bit_length() + 7) // 8, "big")


def b58encode(data: bytes) -> str:
    """Encode bytes as base58, such as a public key read from event data."""
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    number, text = int.from_bytes(data, "big"), ""
    while number:
        number, rest = divmod(number, 58)
        text = alphabet[rest] + text
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + text


# The TradeEvent of the Pump.fun program, field by field, as in its public IDL
# (github.com/pump-fun/pump-public-docs, idl/pump.json). "key" is a 32-byte address.
PUMP_TRADE_EVENT = [
    ("mint", "key"), ("sol_amount", "u64"), ("token_amount", "u64"), ("is_buy", "bool"), ("user", "key"),
    ("timestamp", "u64"), ("virtual_sol_reserves", "u64"), ("virtual_token_reserves", "u64"),
    ("real_sol_reserves", "u64"), ("real_token_reserves", "u64"), ("fee_recipient", "key"),
    ("fee_basis_points", "u64"), ("fee", "u64"), ("creator", "key"), ("creator_fee_basis_points", "u64"),
    ("creator_fee", "u64"), ("track_volume", "bool"), ("total_unclaimed_tokens", "u64"),
    ("total_claimed_tokens", "u64"), ("current_sol_volume", "u64"), ("last_update_timestamp", "u64"),
    ("ix_name", "string"), ("mayhem_mode", "bool"), ("cashback_fee_basis_points", "u64"), ("cashback", "u64"),
    ("buyback_fee_basis_points", "u64"), ("buyback_fee", "u64"), ("shareholders", "shares"),
    ("quote_mint", "key"), ("quote_amount", "u64"), ("virtual_quote_reserves", "u64"),
    ("real_quote_reserves", "u64"), ("holder_rewards_bps", "u64"), ("holder_rewards", "u64"),
    ("creator_fee_unclaimed", "u64"), ("quote_transfer_fee", "u64"), ("block0_fee", "u64"),
]
PUMP_TRADE_EVENT_TAG = hashlib.sha256(b"event:TradeEvent").digest()[:8]


def pump_trade_events(tx: dict) -> list[dict]:
    """The Pump.fun TradeEvents of one transaction (a `getTransaction` answer), decoded.

    The program writes each event as base64 into a "Program data:" log line. An event that
    is older than a field simply ends before it; such fields are left out.
    """
    import base64

    events = []
    for line in tx["meta"]["logMessages"]:
        if not line.startswith("Program data: "):
            continue
        data = base64.b64decode(line[len("Program data: "):])
        if data[:8] != PUMP_TRADE_EVENT_TAG:
            continue
        event, at = {}, 8
        for name, kind in PUMP_TRADE_EVENT:
            if at >= len(data):
                break
            if kind == "key":
                event[name], at = b58encode(data[at:at + 32]), at + 32
            elif kind == "u64":
                event[name], at = int.from_bytes(data[at:at + 8], "little"), at + 8
            elif kind == "bool":
                event[name], at = bool(data[at]), at + 1
            elif kind == "string":
                size = int.from_bytes(data[at:at + 4], "little")
                event[name], at = data[at + 4:at + 4 + size].decode(), at + 4 + size
            else:  # shares: a list of (address, share in basis points)
                count, at = int.from_bytes(data[at:at + 4], "little"), at + 4
                event[name] = [(b58encode(data[at + 34 * i:at + 34 * i + 32]),
                                int.from_bytes(data[at + 34 * i + 32:at + 34 * i + 34], "little"))
                               for i in range(count)]
                at += 34 * count
        events.append(event)
    return events


def short(address: str) -> str:
    """Shorten a wallet or signature for printing: 9xQe…Vp3k."""
    return f"{address[:4]}…{address[-4:]}" if len(address) > 12 else address


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        if value.tzinfo is not None:  # print every time in UTC
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    if isinstance(value, Decimal):
        return float(value)
    return value


def show(rows: list[dict]) -> None:
    """Print rows as a text table.

    The documentation build sets OCD_RESULT_JSON; the same rows are then also
    written there, and that file is what the published page displays.
    """
    rows = [{key: _plain(value) for key, value in row.items()} for row in rows]
    target = os.environ.get("OCD_RESULT_JSON")
    if target:
        Path(target).write_text(json.dumps(rows))
    if not rows:
        print("(no rows)")
        return
    columns = list(rows[0])
    cells = [[short(str(row[c])) if isinstance(row[c], str) else str(row[c]) for c in columns] for row in rows]
    widths = [max(len(c), *(len(line[i]) for line in cells)) for i, c in enumerate(columns)]
    print("  ".join(c.ljust(w) for c, w in zip(columns, widths)))
    for line in cells:
        print("  ".join(v.ljust(w) for v, w in zip(line, widths)))


# ---------------------------------------------------------------------------
# Shared SQL for the Jito searchers research (examples/research/jito_searchers)
# ---------------------------------------------------------------------------

def leaders_sql(t_from: str, t_to: str) -> str:
    """CTE body: the leader client of every slot whose block_time is in [t_from, t_to).

    Use as `leaders AS (<this>)`; pass `client_params()` with the query.
    """
    return f"""
        SELECT slot, {client_of('v')} AS client
        FROM (SELECT slot, trim(BOTH '\\0' FROM toString(validator)) AS v
              FROM solana_blocks WHERE block_time >= {t_from} AND block_time < {t_to})"""


def bursts_sql(t_from: str, t_to: str, slots: str | None = None) -> str:
    """CTE body: every transaction our Frankfurt shred receiver saw in [t_from, t_to), with its burst.

    Columns: slot, tx_idx, ts, ms (since the slot's first transaction arrived),
    burst (0, 1, 2, ... within the slot; a new one starts after 10 ms with no
    transaction, which on a BAM leader is one 40 ms auction), pos (0 = first and
    1 = last transaction of its burst) and burst_size. With `slots` (a subquery
    returning slot numbers) only those slots are read.
    """
    only = f"AND slot GLOBAL IN ({slots})" if slots else ""
    return f"""
        SELECT slot, tx_idx, ts, ms, burst,
            (row_number() OVER (PARTITION BY slot, burst ORDER BY tx_idx) - 1)
                / greatest(count() OVER (PARTITION BY slot, burst) - 1, 1) AS pos,
            count() OVER (PARTITION BY slot, burst) AS burst_size
        FROM (
            SELECT slot, tx_idx, ts, ms,
                sum(new_burst) OVER (PARTITION BY slot ORDER BY tx_idx
                                     ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS burst
            FROM (
                SELECT slot, tx_idx, ts, ms,
                    if(ms - lagInFrame(ms, 1, ms) OVER (PARTITION BY slot ORDER BY tx_idx
                           ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) >= 10, 1, 0) AS new_burst
                FROM (
                    SELECT slot, tx_idx, ts,
                        dateDiff('microsecond', min(ts) OVER (PARTITION BY slot), ts) / 1000 AS ms
                    FROM indexer3_tx_timestamps_shreds_reflow_fra
                    WHERE ts >= {t_from} AND ts < {t_to} {only}
                )
            )
        )"""


def auction_slots_sql() -> str:
    """CTE body: slots of the `bursts` CTE that show the auction beat themselves: at least two
    gaps between burst starts and at least half of them 35-45 ms. A BAM validator that cannot
    reach its auction falls back to ordinary scheduling, and such slots fail this test.
    Columns: slot. Needs the `bursts` CTE."""
    return """
        SELECT slot FROM (
            SELECT slot, ms - lagInFrame(toNullable(ms), 1, NULL) OVER (PARTITION BY slot ORDER BY burst) AS gap
            FROM (SELECT slot, burst, min(ms) AS ms FROM bursts GROUP BY slot, burst)
        )
        WHERE gap IS NOT NULL
        GROUP BY slot
        HAVING count() >= 2 AND countIf(gap BETWEEN 35 AND 45) * 2 >= count()"""


def creating_slot_buys(t_from: str, t_to: str, gossip: str, auctions: str) -> list[dict]:
    """Every Pump.fun buy attempt by another wallet in the slot where the token was created, for
    launches created in [t_from, t_to).

    Columns: wallet, mint, creator, slot_kind ('BAM auction' = a validator that runs auctions and
    this slot shows them, 'BAM fallback' = such a validator in a slot without the beat, 'Jito',
    'other'), burst_after_create (burst of the buy minus burst of the create: 0 = the same burst,
    on a 'BAM auction' slot the same auction), before_create (landed ahead of the create in the
    block, so it failed), in_bundle (inside the creator's Jito bundle), failed, tip (lamports,
    in the buy or the transaction right after it), priority (micro-lamports per compute unit).
    """
    # The hourly queries take minutes and several examples of one article need the same rows,
    # so they are kept on disk for a few hours: one build queries the database once.
    key = hashlib.sha256("|".join([t_from, t_to, (ROOT / gossip).read_text(), (ROOT / auctions).read_text(),
                                   inspect.getsource(_creating_slot_buys)]).encode()).hexdigest()[:16]
    cache = Path(tempfile.gettempdir()) / f"ocd-creating-slot-buys-{key}.json"
    if cache.exists() and time.time() - cache.stat().st_mtime < 6 * 3600:
        return json.loads(cache.read_text())
    hours = query(f"SELECT arrayJoin(timeSlots({t_from}, toUInt32(dateDiff('second', {t_from}, {t_to})), 3600)) AS h")
    out: list[dict] = []
    for h in hours:
        start = f"toDateTime('{h['h']:%Y-%m-%d %H:%M:%S}', 'UTC')"
        out += _creating_slot_buys(start, f"least({start} + INTERVAL 1 HOUR, {t_to})", gossip, auctions)
    cache.write_text(json.dumps(out, default=str))
    return out


def _creating_slot_buys(t_from: str, t_to: str, gossip: str, auctions: str) -> list[dict]:
    t_end = f"{t_to} + INTERVAL 1 MINUTE"
    return query(
        f"""
        WITH
            launches AS (
                SELECT trim(BOTH '\\0' FROM toString(mint)) AS mint, slot AS cslot, tx_idx AS cidx,
                    bundle_size, trim(BOTH '\\0' FROM toString(creator)) AS creator
                FROM pumpfun_token_creation WHERE block_time >= {t_from} AND block_time < {t_to}
            ),
            bursts AS ({bursts_sql(t_from, t_end, "SELECT cslot FROM launches")}),
            auction_slots AS ({auction_slots_sql()}),
            leaders AS ({leaders_sql(t_from, t_end)}),
            tips AS (
                SELECT slot, tx_idx, sum(amount) AS tip
                FROM jito_tips WHERE block_time >= {t_from} AND block_time < {t_end}
                GROUP BY slot, tx_idx
            )
        SELECT b.signing_wallet AS wallet, l.mint AS mint, l.creator AS creator,
            multiIf(ld.client = 'BAM' AND b.slot IN (SELECT slot FROM auction_slots), 'BAM auction',
                    ld.client = 'BAM', 'BAM fallback', ld.client) AS slot_kind,
            toInt32(x.burst) - toInt32(c.burst) AS burst_after_create,
            b.tx_idx < l.cidx AS before_create,
            l.bundle_size > 1 AND b.tx_idx > l.cidx AND b.tx_idx - l.cidx < l.bundle_size AS in_bundle,
            b.failed AS failed, greatest(t0.tip, t1.tip) AS tip, b.provided_gas_fee AS priority
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin AND l.cslot = b.slot
        JOIN bursts AS c ON c.slot = l.cslot AND c.tx_idx = l.cidx
        JOIN bursts AS x ON x.slot = b.slot AND x.tx_idx = b.tx_idx
        JOIN leaders AS ld ON ld.slot = b.slot
        LEFT JOIN tips AS t0 ON t0.slot = b.slot AND t0.tx_idx = b.tx_idx
        LEFT JOIN tips AS t1 ON t1.slot = b.slot AND t1.tx_idx = b.tx_idx + 1
        WHERE b.block_time >= {t_from} AND b.block_time < {t_end}
          AND b.direction = 'buy' AND b.signing_wallet != l.creator AND b.tx_idx != l.cidx
        """,
        client_params(gossip, auctions),
    )


def same_auction(r: dict) -> bool:
    """A buy released in the same BAM auction as the create, after it, outside the creator's bundle."""
    return (r["slot_kind"] == "BAM auction" and r["burst_after_create"] == 0
            and not r["before_create"] and not r["in_bundle"])


def searchers(rows: list[dict]) -> set[str]:
    """Wallets that buy in the same BAM auction as the create (see same_auction) on launches of at
    least two different creators, never try to buy a token before its create, and are not funded
    by the creator or by the creator's own first funder (self-snipes).
    """
    early = {r["wallet"] for r in rows if r["before_create"]}
    creators: dict[str, set] = {}
    for r in rows:
        if same_auction(r):
            creators.setdefault(r["wallet"], set()).add(r["creator"])
    candidates = {w for w, c in creators.items() if len(c) >= 2 and w not in early}
    if not candidates:
        return set()
    accounts = sorted(candidates | {c for w in candidates for c in creators[w]})
    funder = {r["wallet"]: r["funder"] for r in query(
        """
        SELECT dst_wallet AS wallet, argMin(src_wallet, (slot, tx_idx)) AS funder
        FROM indexer3_sol_fundings
        WHERE dst_wallet IN {a:Array(String)} AND dst_pre_balance = 0
        GROUP BY dst_wallet
        """,
        {"a": accounts},
    )}

    def self_snipe(wallet: str) -> bool:
        f = funder.get(wallet)
        return f is not None and any(f == c or f == funder.get(c) for c in creators[wallet])

    return {w for w in candidates if not self_snipe(w)}
