-- How often wallet 6Z91…VtAb has the create before it is public, 17 Dec to 24 Dec 2026 UTC.
-- For every launch it tried to buy from 50 slots before the create to one slot after it:
--   before_create  an attempt sits before the create (earlier slot, or earlier in the block)
--   at_create      an attempt reached our Frankfurt shred receiver no later than 2 ms after
--                  the create, in another transaction. Nobody reacts to a create in 2 ms.
WITH
    toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
    toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
    launches AS (
        SELECT mint, slot AS cslot, tx_idx AS cidx
        FROM pumpfun_token_creation
        WHERE block_time >= t_from AND block_time < t_to
    ),
    attempts AS (
        SELECT b.base_coin AS mint, b.slot AS slot, b.tx_idx AS tx_idx, max(b.failed) AS failed,
            any(l.cslot) AS cslot, any(l.cidx) AS cidx
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin
        WHERE b.block_time >= t_from - INTERVAL 1 MINUTE AND b.block_time < t_to
          AND b.signing_wallet = '6Z91Dgiz9E44bMW11rQuMBjt1NwwPoQGXFNZieGfVtAb'
          AND b.direction = 'buy'
          AND b.slot >= l.cslot - 50 AND b.slot <= l.cslot + 1
        GROUP BY mint, slot, tx_idx
    ),
    seen AS (
        SELECT toUInt32(slot) AS slot, toUInt16(tx_idx) AS tx_idx, min(ts) AS seen_at
        FROM indexer3_tx_timestamps_shreds_reflow_fra
        WHERE ts >= t_from - INTERVAL 1 MINUTE AND ts < t_to + INTERVAL 1 MINUTE
          AND (slot, tx_idx) GLOBAL IN (
              SELECT toUInt64(slot), toUInt32(tx_idx) FROM attempts
              UNION DISTINCT
              SELECT toUInt64(cslot), toUInt32(cidx) FROM attempts)
        GROUP BY slot, tx_idx
    ),
    timed AS (
        SELECT a.mint AS mint, a.failed AS failed,
            a.slot < a.cslot OR (a.slot = a.cslot AND a.tx_idx < a.cidx) AS before_create,
            a.slot = a.cslot AND dateDiff('microsecond', c.seen_at, s.seen_at) <= 2000 AS at_create
        FROM attempts AS a
        LEFT JOIN seen AS s ON s.slot = a.slot AND s.tx_idx = a.tx_idx
        LEFT JOIN seen AS c ON c.slot = a.cslot AND c.tx_idx = a.cidx
    ),
    per_launch AS (
        SELECT mint, max(before_create) AS pre, max(before_create OR at_create) AS early,
            max((before_create OR at_create) AND failed = 0) AS early_bought, max(failed = 0) AS any_bought
        FROM timed GROUP BY mint
    )
SELECT
    count() AS launches_tried,
    sum(any_bought) AS bought,
    sum(pre) AS attempt_before_create,
    sum(early) AS attempt_before_or_at_create,
    round(sum(early) / count() * 100, 1) AS pct_of_tried,
    sum(early_bought) AS bought_at_create
FROM per_launch
