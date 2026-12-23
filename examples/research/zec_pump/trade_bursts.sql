-- The evening as a log: five wallets, their orders grouped into bursts of 10 minutes (500 ZEC or more).
-- When the first order of the burst was placed and filled, how much, at what price, with which kind of order.
-- taker_share 1 = everything was taken from the book; 0 = the orders rested and others filled them.
-- Order type and time in force come from hl.order_statuses, which is sorted by wallet.
WITH
cast AS (
    SELECT c.1 AS role, c.2 AS user
    FROM (SELECT arrayJoin([
        ('whale', '0xe614c6ce456226e0911df26cefe160d83843a519'),
        ('pyramider', '0x5f2e7489ebffdd736154ae818d398256753c9e2d'),
        ('holder with a stop', '0x0c4a3a7ac74d43732f9b5ea507f01ab72a381b19'),
        ('momentum trader', '0xc6713205842e17bd2dbb284e58cd0147f26e411d'),
        ('top caller', '0x9e2cbb5d800181c1ef21b25010dc4ea80eeb5508')]) AS c)
),
orders AS (
    SELECT user, oid, min(block_time) AS placed_at,
        any(if(order_type = 'Limit', concat('limit ', ifNull(tif, '')), lower(order_type))) AS kind
    FROM hl.order_statuses
    WHERE user IN (SELECT user FROM cast) AND coin = 'ZEC'
      AND block_time BETWEEN '2026-12-22 12:00:00' AND '2026-12-22 23:00:00'
    GROUP BY user, oid
)
SELECT formatDateTime(min(o.placed_at), '%H:%i') AS placed_utc,
    formatDateTime(min(f.block_time), '%H:%i:%S') AS filled_utc,
    c.role AS role,
    if(f.side = 'B', 'buy', 'sell') AS action,
    round(sum(toFloat64(f.sz))) AS zec,
    round(sum(toFloat64(f.px * f.sz)) / sum(toFloat64(f.sz)), 1) AS avg_px,
    arrayStringConcat(arraySort(groupUniqArray(o.kind)), ', ') AS order_kinds,
    round(sumIf(toFloat64(f.sz), f.crossed) / sum(toFloat64(f.sz)), 2) AS taker_share
FROM hl.fills AS f
JOIN cast AS c ON c.user = f.user
LEFT JOIN orders AS o ON o.user = f.user AND o.oid = f.oid
WHERE f.coin = 'ZEC' AND f.block_time BETWEEN '2026-12-22 17:30:00' AND '2026-12-22 23:00:00'
GROUP BY c.role, f.user, f.side, toStartOfInterval(f.block_time, INTERVAL 10 MINUTE)
HAVING zec >= 500
ORDER BY filled_utc
