"""How often, and for how long, could you buy ZEC on one book and sell it higher on another?

Every 100 ms from 18:00 to 23:00 UTC we take the best bid and ask of four books. A gap is open when
one book's bid is at least 10 bps above another book's ask: roughly what two taker fees cost
(Hyperliquid 4.5 bps, Binance 5 bps on the base tier). Consecutive 100 ms steps form one episode.
"""

from statistics import median

import ocd

T0, T1, IGNITION = "2026-12-22 18:00:00", "2026-12-22 23:00:00", "2026-12-22 19:53:03"
STEP_MS, MIN_EDGE = 100, 0.0010

HL_BOOK = """
    SELECT intDiv(toUnixTimestamp64Milli(block_time), {step}) AS step,
        argMax(toFloat64(bids[1].px), block_number) AS bid, argMax(toFloat64(asks[1].px), block_number) AS ask
    FROM hl.l2_top20_verified
    WHERE coin = '{coin}' AND block_time BETWEEN '{t0}' AND '{t1}'
    GROUP BY step ORDER BY step
"""
BINANCE_BOOK = """
    SELECT intDiv(toUnixTimestamp64Milli(recv_time), {step}) AS step,
        argMax(toFloat64(bid_px), recv_time) AS bid, argMax(toFloat64(ask_px), recv_time) AS ask
    FROM binance.book_ticker
    WHERE market = '{market}' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '{t0}' AND '{t1}'
    GROUP BY step ORDER BY step
"""
args = dict(step=STEP_MS, t0=T0, t1=T1)
books = {
    "HL perp": ocd.hl_query(HL_BOOK.format(coin="ZEC", **args)),
    "HL spot": ocd.hl_query(HL_BOOK.format(coin="@272", **args)),
    "Binance perp": ocd.hl_query(BINANCE_BOOK.format(market="usdm", **args)),
    "Binance spot": ocd.hl_query(BINANCE_BOOK.format(market="spot", **args)),
}


def on_grid(rows: list[dict], steps: range) -> list[tuple[float, float]]:
    """Forward-fill a book onto the 100 ms grid: the last quote at or before each step."""
    out, i, last = [], 0, None
    for s in steps:
        while i < len(rows) and rows[i]["step"] <= s:
            last = (rows[i]["bid"], rows[i]["ask"])
            i += 1
        out.append(last)
    return out


first = max(rows[0]["step"] for rows in books.values())
steps = range(first, ocd.hl_query(f"SELECT intDiv(toUnixTimestamp64Milli(toDateTime64('{T1}', 3, 'UTC')), {STEP_MS}) AS s")[0]["s"])
grid = {name: on_grid(rows, steps) for name, rows in books.items()}
ignition_step = ocd.hl_query(f"SELECT intDiv(toUnixTimestamp64Milli(toDateTime64('{IGNITION}', 3, 'UTC')), {STEP_MS}) AS s")[0]["s"]

out = []
pairs = [("HL perp", "Binance perp"), ("HL spot", "Binance spot"), ("HL spot", "HL perp"), ("Binance perp", "Binance spot")]
for a, b in pairs:
    for period, keep in (("before 19:53", lambda s: s < ignition_step), ("19:53 to 23:00", lambda s: s >= ignition_step)):
        episodes, current, total = [], None, 0
        for k, s in enumerate(steps):
            if not keep(s):
                continue
            total += 1
            (a_bid, a_ask), (b_bid, b_ask) = grid[a][k], grid[b][k]
            edge = max(a_bid / b_ask - 1, b_bid / a_ask - 1)  # sell on one book, buy on the other
            if edge >= MIN_EDGE:
                current = current or {"steps": 0, "max": 0.0}
                current["steps"] += 1
                current["max"] = max(current["max"], edge)
            elif current:
                episodes.append(current)
                current = None
        if current:
            episodes.append(current)
        lengths = [e["steps"] * STEP_MS / 1000 for e in episodes]
        out.append({
            "books": f"{a} / {b}", "period": period, "episodes": len(episodes),
            "pct_of_time_open": round(100 * sum(e["steps"] for e in episodes) / total, 1),
            "median_s": median(lengths) if lengths else None, "longest_s": max(lengths, default=None),
            "max_edge_bps": round(1e4 * max((e["max"] for e in episodes), default=0), 1),
        })
ocd.show(out)
