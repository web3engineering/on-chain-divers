"""How many lag arbitrageurs are there, and what did they do that evening?

1. Find them from the past. For every market order on the ZEC perp from 17 December 01:00 to
   22 December 18:00 UTC, compare its fill price with the Binance perp mid at that moment. A normal
   taker pays the spread, so its price is a little worse than Binance. A lag arbitrageur buys on
   Hyperliquid when Binance is already higher and sells when it is already lower. We call a wallet
   a lag arbitrageur if it sent at least 50 such orders on at least 4 different days, and two thirds
   of its taker volume was filled 3 bps or more better than the Binance mid.
2. See what those wallets, the sprinter and everyone else did on the evening of the move:
   wallets active, share of taker volume (in the past and that evening), who bought in the two
   seconds when Hyperliquid lagged Binance, and how much ZEC each group bought net by 23:00.
"""

import ocd

SPRINTER = "0xd5cc4dffb8cddd3e36cb73b21749aeedb4f6af21"
FADER = "0xfc667adba8d4837586078f4fdcdc29804337ca06"

PAST = """
WITH
binance AS (
    SELECT 'ZEC' AS coin, toDateTime64(intDiv(toUnixTimestamp64Milli(recv_time), 100) / 10, 3, 'UTC') AS t,
        argMax((toFloat64(bid_px) + toFloat64(ask_px)) / 2, recv_time) AS mid
    FROM binance.book_ticker
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-17 01:00:00' AND '2026-12-22 18:00:00'
    GROUP BY t
),
orders AS (
    SELECT coin, user, oid, if(any(side) = 'B', 1, -1) AS dir, min(block_time) AS t,
        sum(toFloat64(px * sz)) AS usd, sum(toFloat64(px * sz)) / sum(toFloat64(sz)) AS avg_px
    FROM hl.fills
    WHERE coin = 'ZEC' AND crossed AND block_time BETWEEN '2026-12-17 01:01:00' AND '2026-12-22 18:00:00'
    GROUP BY coin, user, oid
)
SELECT o.user AS user, count() AS orders, uniqExact(toDate(o.t)) AS days, sum(o.usd) AS usd,
    sumIf(o.usd, o.dir * (b.mid / o.avg_px - 1) * 1e4 >= 3) / sum(o.usd) AS share_better_than_binance
FROM orders AS o
ASOF JOIN binance AS b ON o.coin = b.coin AND o.t >= b.t
GROUP BY user
"""

EVENING = """
SELECT user,
    sumIf(toFloat64(px * sz), crossed) AS taker_usd,
    sumIf(toFloat64(px * sz), NOT crossed) AS maker_usd,
    sumIf(toFloat64(px * sz), crossed AND side = 'B'
          AND block_time BETWEEN '2026-12-22 19:53:03.3' AND '2026-12-22 19:53:05.4') AS lag_buy_usd,
    argMin(toFloat64(start_position), (block_number, src_line, ev_idx)) AS start_zec,
    argMax(toFloat64(start_position) + if(side = 'B', 1, -1) * toFloat64(sz), (block_number, src_line, ev_idx)) AS end_zec
FROM hl.fills
WHERE coin = 'ZEC' AND block_time >= '2026-12-22 18:00:00' AND block_time < '2026-12-22 23:00:00'
GROUP BY user
"""

past = ocd.hl_query(PAST)
past_usd = sum(r["usd"] for r in past)
arbs = {r["user"]: r for r in past if r["orders"] >= 50 and r["days"] >= 4 and r["share_better_than_binance"] >= 2 / 3}
evening = ocd.hl_query(EVENING)
taker_total = sum(r["taker_usd"] for r in evening)


def line(name: str, users: set[str]) -> dict:
    rows = [r for r in evening if r["user"] in users]
    return {
        "group": name,
        "wallets": len(rows),
        "lag_buyers": sum(1 for r in rows if r["lag_buy_usd"] > 0),
        "lag_buys_usd_k": round(sum(r["lag_buy_usd"] for r in rows) / 1e3),
        "net_bought_zec": round(sum(r["end_zec"] - r["start_zec"] for r in rows)),
        "usual_vol_pct": round(100 * sum(r["usd"] for r in past if r["user"] in users) / past_usd, 1),
        "evening_vol_pct": round(100 * sum(r["taker_usd"] for r in rows) / taker_total, 1),
    }


everyone = {r["user"] for r in past} | {r["user"] for r in evening}
groups = [
    (f"{len(arbs)} lag arbitrageurs", set(arbs)),
    ("of them: the fader", {FADER} & set(arbs)),
    ("the sprinter", {SPRINTER}),
    ("everyone else", everyone - set(arbs) - {SPRINTER}),
]
ocd.show([line(name, users) for name, users in groups])
