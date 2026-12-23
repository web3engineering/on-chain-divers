-- How three large ZEC perp makers changed their quoting. Every new post-only (Alo) order they placed
-- on ZEC within 1% of the mid: its distance from the mid at that block, and its size.
-- "before" = 18:00 to 19:53:03, "after" = the ten minutes after it, "late" = 21:00 to 23:00 UTC.
-- hl.order_statuses is sorted by wallet, so filtering on the wallets keeps this query cheap.
WITH
mids AS (
    SELECT coin, block_time AS t, (toFloat64(bids[1].px) + toFloat64(asks[1].px)) / 2 AS mid
    FROM hl.l2_top20_verified
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:59:00' AND '2026-12-22 23:00:00'
),
posted AS (
    SELECT user, coin, block_time AS t, toFloat64(limit_px) AS px, toFloat64(sz) AS sz,
        multiIf(block_time < '2026-12-22 19:53:03', 'before', block_time < '2026-12-22 20:03:03', 'first 10 min',
                block_time < '2026-12-22 21:00:00', 'middle', 'late') AS period
    FROM hl.order_statuses
    WHERE user IN ('0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00', '0xa382fa9f4bb1dd4e3120cf0507a67384ad1ef1f7',
                   '0x5323b92268b4e140ac2133c677e991cd9ad1b23c')
      AND coin = 'ZEC' AND status = 'open' AND tif = 'Alo'
      AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
)
SELECT p.user AS wallet,
    round(medianIf(abs(p.px / m.mid - 1) * 1e4, period = 'before'), 1) AS dist_bps_before,
    round(medianIf(abs(p.px / m.mid - 1) * 1e4, period = 'first 10 min'), 1) AS dist_bps_after,
    round(countIf(period = 'before') / 113) AS orders_min_before,
    round(countIf(period = 'first 10 min') / 10) AS orders_min_after,
    round(medianIf(p.px * p.sz, period = 'before')) AS order_usd_before,
    round(medianIf(p.px * p.sz, period = 'late')) AS order_usd_late
FROM posted AS p
ASOF JOIN mids AS m ON p.coin = m.coin AND p.t >= m.t
WHERE abs(p.px / m.mid - 1) <= 0.01
GROUP BY wallet
ORDER BY orders_min_before DESC
