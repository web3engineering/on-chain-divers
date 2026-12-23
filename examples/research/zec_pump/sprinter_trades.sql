-- Every ZEC perp order of the sprinter that evening. gain_pct compares each sale with the entry price; pnl_usd is after fees.
WITH orders AS (
    SELECT oid, any(side) AS side, min(block_time) AS t, sum(toFloat64(sz)) AS zec,
        sum(toFloat64(px * sz)) / sum(toFloat64(sz)) AS avg_px, count() AS fills,
        sum(toFloat64(closed_pnl)) - sum(toFloat64(fee)) AS pnl_usd
    FROM hl.fills
    WHERE coin = 'ZEC' AND user = '0xd5cc4dffb8cddd3e36cb73b21749aeedb4f6af21'
      AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
    GROUP BY oid
)
SELECT substring(toString(t), 12, 12) AS time_utc, if(side = 'B', 'buy', 'sell') AS action,
    round(zec, 1) AS zec, round(avg_px, 2) AS avg_px, fills,
    round((avg_px / (SELECT avg_px FROM orders WHERE side = 'B') - 1) * 100, 1) AS gain_pct,
    round(pnl_usd) AS pnl_usd
FROM orders
ORDER BY t
