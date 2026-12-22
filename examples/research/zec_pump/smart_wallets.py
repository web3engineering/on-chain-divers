"""Could the early ZEC buyers have been spotted from their past trades?

1. Score every wallet on its past: each market order of $50k or more on any Hyperliquid market
   from 16 December 22:00 to 22 December 17:00 UTC, and how far the price moved its way one hour
   later (the 1-hour markout, in bps). Wallets with at least 10 such orders get a score.
2. Take every wallet that net bought at least $50k of ZEC (perp or spot) between 19:00 and the
   ignition at 19:53:03, and look up its score and rank.
"""

import ocd

SCORES = """
WITH
orders AS (
    SELECT user, coin, if(any(side) = 'B', 1, -1) AS dir, min(block_time) AS t,
        sum(toFloat64(px * sz)) AS usd, sum(toFloat64(px * sz)) / sum(toFloat64(sz)) AS avg_px
    FROM hl.fills
    WHERE crossed AND block_time BETWEEN '2026-12-16 22:00:00' AND '2026-12-22 17:00:00'
    GROUP BY user, coin, oid
    HAVING usd >= 50000
),
minute_px AS (
    SELECT coin, toStartOfMinute(block_time) AS m, argMax(toFloat64(px), (block_number, tid)) AS px
    FROM hl.fills
    WHERE block_time BETWEEN '2026-12-16 22:00:00' AND '2026-12-22 18:00:00'
      AND coin IN (SELECT DISTINCT coin FROM orders)
    GROUP BY coin, m
)
SELECT o.user AS user, count() AS big_orders, avg(o.dir * (p.px / o.avg_px - 1) * 1e4) AS markout_1h_bps
FROM orders AS o
ASOF JOIN minute_px AS p ON o.coin = p.coin AND toStartOfMinute(o.t) + INTERVAL 60 MINUTE <= p.m
GROUP BY user
HAVING big_orders >= 10
"""

BUYERS = """
SELECT user, sum(if(side = 'B', 1, -1) * toFloat64(px * sz)) AS net_bought_usd,
    groupUniqArray(coin) AS books, min(block_time) AS first_trade
FROM hl.fills
WHERE coin IN ('ZEC', '@272') AND block_time BETWEEN '2026-12-22 19:00:00' AND '2026-12-22 19:53:03'
GROUP BY user
HAVING net_bought_usd >= 50000
ORDER BY net_bought_usd DESC
"""

scores = sorted(ocd.hl_query(SCORES), key=lambda r: -r["markout_1h_bps"])
rank = {r["user"]: (i + 1, r) for i, r in enumerate(scores)}
rows = []
for b in ocd.hl_query(BUYERS):
    place, score = rank.get(b["user"], (None, None))
    rows.append({
        "wallet": b["user"], "net_bought_usd_k": round(b["net_bought_usd"] / 1e3),
        "books": ", ".join(sorted(b["books"])), "first_trade": b["first_trade"],
        "past_big_orders": score["big_orders"] if score else 0,
        "past_markout_1h_bps": round(score["markout_1h_bps"], 1) if score else None,
        "rank": f"{place} of {len(scores)}" if place else "not scored",
    })
ocd.show(rows)
