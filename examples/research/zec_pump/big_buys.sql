-- Unusually large market buys on the Hyperliquid ZEC perp in the hour before the ignition.
-- "Large" = above the 99.9th percentile of market buy orders over the 24 hours before (one order = one oid).
-- For each wallet: how its ZEC position and profit looked at 23:00 UTC.
WITH
threshold AS (
    SELECT quantile(0.999)(usd) AS usd
    FROM (
        SELECT sum(toFloat64(px * sz)) AS usd
        FROM hl.fills
        WHERE coin = 'ZEC' AND crossed AND side = 'B' AND block_time BETWEEN '2026-12-21 19:00:00' AND '2026-12-22 19:00:00'
        GROUP BY user, oid
    )
),
big AS (
    SELECT user, oid, min(block_time) AS bought_at, sum(toFloat64(px * sz)) AS usd,
        sum(toFloat64(px * sz)) / sum(toFloat64(sz)) AS avg_px
    FROM hl.fills
    WHERE coin = 'ZEC' AND crossed AND side = 'B' AND block_time BETWEEN '2026-12-22 18:53:00' AND '2026-12-22 19:53:03'
    GROUP BY user, oid
    HAVING usd >= 0.5 * (SELECT usd FROM threshold)
),
after AS (
    SELECT user,
        argMax(toFloat64(start_position) + if(side = 'B', 1, -1) * toFloat64(sz), (block_number, tid)) AS position_23h,
        sumIf(toFloat64(closed_pnl), block_time > '2026-12-22 19:53:03') AS realized_after_usd,
        maxIf(block_time, side = 'A') AS last_sell
    FROM hl.fills
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
      AND user IN (SELECT user FROM big)
    GROUP BY user
)
SELECT b.user AS wallet, b.bought_at, round(b.usd / 1e3) AS usd_k,
    round(b.usd / (SELECT usd FROM threshold), 2) AS x_p999, round(b.avg_px, 2) AS avg_px,
    round(a.position_23h) AS zec_left_23h, round(a.realized_after_usd / 1e3, 1) AS realized_after_usd_k, a.last_sell
FROM big AS b
JOIN after AS a USING user
ORDER BY bought_at
