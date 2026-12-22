-- Every ZEC perp order of the two largest early buyers that got filled, 17:30-23:00 UTC.
-- tif: Ioc = take what is there now (a market order), Gtc = rest in the book, Alo = rest only (post-only).
WITH filled AS (
    SELECT user, oid, any(side) AS side, min(block_time) AS first_fill, sum(toFloat64(sz)) AS zec,
        sum(toFloat64(px * sz)) / sum(toFloat64(sz)) AS avg_px, sumIf(toFloat64(sz), crossed) / sum(toFloat64(sz)) AS taker_share
    FROM hl.fills
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:30:00' AND '2026-12-22 23:00:00'
      AND user IN ('0xc6713205842e17bd2dbb284e58cd0147f26e411d', '0x0c4a3a7ac74d43732f9b5ea507f01ab72a381b19')
    GROUP BY user, oid
),
orders AS (
    SELECT user, oid, any(tif) AS tif, any(order_type) AS order_type, min(block_time) AS placed_at, any(toFloat64(limit_px)) AS limit_px
    FROM hl.order_statuses
    WHERE user IN ('0xc6713205842e17bd2dbb284e58cd0147f26e411d', '0x0c4a3a7ac74d43732f9b5ea507f01ab72a381b19')
      AND coin = 'ZEC' AND block_time BETWEEN '2026-12-22 12:00:00' AND '2026-12-22 23:00:00'
    GROUP BY user, oid
)
SELECT f.user AS wallet, formatDateTime(o.placed_at, '%H:%i:%S') AS placed_utc, formatDateTime(f.first_fill, '%H:%i:%S') AS filled_utc,
    f.side, o.tif, o.order_type, o.limit_px, round(f.zec, 1) AS zec, round(f.avg_px, 2) AS avg_px, round(f.taker_share, 2) AS taker_share
FROM filled AS f
LEFT JOIN orders AS o USING (user, oid)
ORDER BY wallet, f.first_fill
