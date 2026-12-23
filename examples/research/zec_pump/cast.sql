-- Nine wallets, nine ways to trade the same evening on the Hyperliquid ZEC perp, 18:00-23:00 UTC.
-- start_zec / end_zec: the position at 18:00 and at 23:00 (negative = short).
-- pnl_usd_k: all ZEC perp trading on Hyperliquid, with the open position marked at the 23:00 price
-- and the 18:00 position marked at the 18:00 price. Positions on other venues are not visible here.
WITH
cast AS (
    SELECT c.1 AS role, c.2 AS user, c.3 AS ord
    FROM (SELECT arrayJoin([
        ('sprinter', '0xd5cc4dffb8cddd3e36cb73b21749aeedb4f6af21', 1),
        ('whale', '0xe614c6ce456226e0911df26cefe160d83843a519', 2),
        ('pyramider', '0x5f2e7489ebffdd736154ae818d398256753c9e2d', 3),
        ('momentum trader', '0xc6713205842e17bd2dbb284e58cd0147f26e411d', 4),
        ('holder with a stop', '0x0c4a3a7ac74d43732f9b5ea507f01ab72a381b19', 5),
        ('top caller', '0x9e2cbb5d800181c1ef21b25010dc4ea80eeb5508', 6),
        ('fader', '0xfc667adba8d4837586078f4fdcdc29804337ca06', 7),
        ('largest maker', '0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00', 8),
        ('flat maker', '0xa382fa9f4bb1dd4e3120cf0507a67384ad1ef1f7', 9)]) AS c)
),
prices AS (
    SELECT argMin(toFloat64(px), (block_number, tid)) AS p18, argMax(toFloat64(px), (block_number, tid)) AS p23
    FROM hl.fills
    WHERE coin = 'ZEC' AND block_time >= '2026-12-22 18:00:00' AND block_time < '2026-12-22 23:00:00'
)
SELECT c.role AS role, f.user AS wallet,
    round((sum(if(side = 'B', -1, 1) * toFloat64(px * sz)) - sum(toFloat64(fee))
        + end_zec * (SELECT p23 FROM prices) - start_zec * (SELECT p18 FROM prices)) / 1e3) AS pnl_usd_k,
    round(argMin(toFloat64(start_position), (block_number, src_line, ev_idx))) AS start_zec,
    round(sumIf(toFloat64(sz), side = 'B')) AS bought_zec,
    round(sumIf(toFloat64(sz), side = 'A')) AS sold_zec,
    round(argMax(toFloat64(start_position) + if(side = 'B', 1, -1) * toFloat64(sz), (block_number, src_line, ev_idx))) AS end_zec,
    uniqExact(oid) AS orders,
    round(sumIf(toFloat64(sz), crossed) / sum(toFloat64(sz)), 2) AS taker_share
FROM hl.fills AS f
JOIN cast AS c ON c.user = f.user
WHERE f.coin = 'ZEC' AND f.block_time >= '2026-12-22 18:00:00' AND f.block_time < '2026-12-22 23:00:00'
GROUP BY c.role, f.user, c.ord
ORDER BY c.ord
