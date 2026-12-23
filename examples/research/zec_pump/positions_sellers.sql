-- The other side: who sold to the buyers.
-- ZEC perp position of four wallets on Hyperliquid at the end of every 10 minutes, 18:00-23:00 UTC.
-- Each fill carries the wallet's position before it (start_position), so the position after any
-- fill is start_position plus or minus its size. Between fills the position does not change.
WITH
cast AS (
    SELECT c.1 AS role, c.2 AS user
    FROM (SELECT arrayJoin([
        ('largest maker', '0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00'),
        ('flat maker', '0xa382fa9f4bb1dd4e3120cf0507a67384ad1ef1f7'),
        ('fader', '0xfc667adba8d4837586078f4fdcdc29804337ca06'),
        ('top caller', '0x9e2cbb5d800181c1ef21b25010dc4ea80eeb5508')]) AS c)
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
    round(sumIf(p.position, c.role = 'largest maker')) AS largest_maker,
    round(sumIf(p.position, c.role = 'flat maker')) AS flat_maker,
    round(sumIf(p.position, c.role = 'fader')) AS fader,
    round(sumIf(p.position, c.role = 'top caller')) AS top_caller
FROM grid AS g
CROSS JOIN cast AS c
ASOF LEFT JOIN points AS p ON p.user = c.user AND g.t >= p.t
GROUP BY g.t
ORDER BY g.t
