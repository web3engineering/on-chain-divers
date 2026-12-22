-- How the three largest ZEC perp makers quoted: every new post-only (Alo) order they placed on ZEC,
-- its distance from the mid at that block, and its size. Orders more than 1% from the mid are left out.
-- hl.order_statuses is sorted by wallet, so filtering on the wallets keeps this query cheap.
WITH
mids AS (
    SELECT coin, block_time AS t, (toFloat64(bids[1].px) + toFloat64(asks[1].px)) / 2 AS mid
    FROM hl.l2_top20_verified
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:59:00' AND '2026-12-22 23:00:00'
),
posted AS (
    SELECT user, coin, block_time AS t, side, toFloat64(limit_px) AS px, toFloat64(sz) AS sz
    FROM hl.order_statuses
    WHERE user IN ('0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00', '0xa382fa9f4bb1dd4e3120cf0507a67384ad1ef1f7',
                   '0x5323b92268b4e140ac2133c677e991cd9ad1b23c')
      AND coin = 'ZEC' AND status = 'open' AND tif = 'Alo'
      AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
)
SELECT p.user AS wallet,
    multiIf(p.t < '2026-12-22 19:53:03', 'a: before', p.t < '2026-12-22 20:03:03', 'b: first 10 min',
            p.t < '2026-12-22 21:00:00', 'c: 20:03-21:00', 'd: 21:00-23:00') AS period,
    round(count() / (dateDiff('second', min(p.t), max(p.t)) / 60)) AS orders_per_min,
    round(median(abs(p.px / m.mid - 1) * 1e4), 1) AS median_distance_bps,
    round(quantile(0.1)(abs(p.px / m.mid - 1) * 1e4), 1) AS closest_10pct_bps,
    round(median(p.px * p.sz)) AS median_order_usd,
    round(countIf(p.side = 'B') / count(), 2) AS bid_share
FROM posted AS p
ASOF JOIN mids AS m ON p.coin = m.coin AND p.t >= m.t
WHERE abs(p.px / m.mid - 1) <= 0.01
GROUP BY wallet, period
ORDER BY wallet, period
