-- The buyers.
-- ZEC perp position of four wallets on Hyperliquid at the end of every 10 minutes, 18:00-23:00 UTC.
-- Each fill carries the wallet's position before it (start_position), so the position after any
-- fill is start_position plus or minus its size. Between fills the position does not change.
WITH
cast AS (
    SELECT c.1 AS role, c.2 AS user
    FROM (SELECT arrayJoin([
        ('whale', '0xe614c6ce456226e0911df26cefe160d83843a519'),
        ('pyramider', '0x5f2e7489ebffdd736154ae818d398256753c9e2d'),
        ('momentum trader', '0xc6713205842e17bd2dbb284e58cd0147f26e411d'),
        ('holder with a stop', '0x0c4a3a7ac74d43732f9b5ea507f01ab72a381b19')]) AS c)
),
after_fill AS (
    SELECT user, block_time AS t, block_number, src_line, ev_idx,
        toFloat64(start_position) + if(side = 'B', 1, -1) * toFloat64(sz) AS position,
        toFloat64(start_position) AS position_before
    FROM hl.fills
    WHERE coin = 'ZEC' AND block_time >= '2026-12-22 00:00:00' AND block_time < '2026-12-22 23:00:00'
      AND user IN (SELECT user FROM cast)
),
points AS (
    -- the position after the last fill of each 10 minutes ...
    SELECT user, toStartOfInterval(t, INTERVAL 10 MINUTE) + INTERVAL 10 MINUTE AS t,
        argMax(position, (block_number, src_line, ev_idx)) AS position
    FROM after_fill GROUP BY user, t
    UNION ALL
    -- ... and the position the wallet started the day with
    SELECT user, toDateTime64('2026-12-22 00:00:00', 9, 'UTC'), argMin(position_before, (block_number, src_line, ev_idx))
    FROM after_fill GROUP BY user
),
grid AS (
    SELECT toDateTime64('2026-12-22 18:00:00', 9, 'UTC') + toIntervalMinute(10 * number) AS t FROM numbers(31)
)
SELECT formatDateTime(g.t, '%H:%i') AS t_utc,
    round(sumIf(p.position, c.role = 'whale')) AS whale,
    round(sumIf(p.position, c.role = 'pyramider')) AS pyramider,
    round(sumIf(p.position, c.role = 'momentum trader')) AS momentum_trader,
    round(sumIf(p.position, c.role = 'holder with a stop')) AS holder_with_a_stop
FROM grid AS g
CROSS JOIN cast AS c
ASOF LEFT JOIN points AS p ON p.user = c.user AND g.t >= p.t
GROUP BY g.t
ORDER BY g.t
