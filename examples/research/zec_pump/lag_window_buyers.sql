-- Who bought the Hyperliquid perp while it still lagged Binance (block times 19:53:03.3 to 19:53:05.4 UTC),
-- and what each wallet's ZEC perp trades closed for in profit by 20:30.
WITH lag AS (
    SELECT user, min(block_time) AS bought_at, sum(toFloat64(sz)) AS zec,
        sum(toFloat64(px * sz)) / sum(toFloat64(sz)) AS avg_px
    FROM hl.fills
    WHERE coin = 'ZEC' AND crossed AND side = 'B'
      AND block_time BETWEEN '2026-12-22 19:53:03.3' AND '2026-12-22 19:53:05.4'
    GROUP BY user
    HAVING zec * avg_px >= 5000
)
SELECT l.user AS wallet, substring(toString(l.bought_at), 12, 12) AS bought_at_utc,
    round(l.zec, 1) AS zec, round(l.avg_px, 2) AS avg_px, round(l.zec * l.avg_px / 1e3, 1) AS usd_k,
    round(sum(toFloat64(f.closed_pnl)) / 1e3, 1) AS closed_pnl_by_2030_usd_k,
    formatDateTime(maxIf(f.block_time, f.side = 'A'), '%H:%i:%S') AS last_sell_utc
FROM lag AS l
JOIN hl.fills AS f ON f.user = l.user
WHERE f.coin = 'ZEC' AND f.block_time BETWEEN '2026-12-22 19:53:03.3' AND '2026-12-22 20:30:00'
GROUP BY l.user, l.bought_at, l.zec, l.avg_px
ORDER BY usd_k DESC
