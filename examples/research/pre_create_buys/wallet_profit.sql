-- What the early knowledge is worth to wallet 6Z91…VtAb, 17 Dec to 24 Dec 2026 UTC.
-- Launches it bought in the create's slot or the next one, split by whether it had an attempt
-- before the create or within 2 ms of it (see wallet_known.sql). Net = SOL from sells minus
-- SOL for buys (1.25% curve fee on both) minus the fees of every transaction on the token,
-- failed ones too. SOL-quoted tokens, bonding curve only.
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
        SELECT mint, max(before_create OR at_create) AS early, max(failed = 0) AS any_bought
        FROM timed GROUP BY mint
    ),
    money AS (
        SELECT mint, sumIf(quote, side = 'buy' AND bad = 0) * 1.0125 / 1e9 AS bought_sol,
            (sumIf(quote, side = 'sell' AND bad = 0) * 0.9875 - sumIf(quote, side = 'buy' AND bad = 0) * 1.0125
                - sum(fee)) / 1e9 AS net_sol
        FROM (
            SELECT base_coin AS mint, slot, tx_idx, any(direction) AS side, max(failed) AS bad,
                sum(quote_coin_amount) AS quote, any(s.fee) AS fee
            FROM pumpfun_v2_swaps AS s
            WHERE block_time >= t_from - INTERVAL 1 MINUTE AND block_time < t_to + INTERVAL 1 HOUR
              AND signing_wallet = '6Z91Dgiz9E44bMW11rQuMBjt1NwwPoQGXFNZieGfVtAb'
              AND quote_coin = 'So11111111111111111111111111111111111111112'
              AND base_coin IN (SELECT mint FROM per_launch)
            GROUP BY mint, slot, tx_idx
        )
        GROUP BY mint
    )
SELECT
    if(p.early, 'knew the create early', 'reacted to the create') AS how,
    count() AS launches_bought,
    round(sum(m.bought_sol)) AS bought_sol,
    round(sum(m.net_sol)) AS net_sol,
    round(sum(m.net_sol) / sum(sum(m.net_sol)) OVER () * 100) AS pct_of_net,
    round(sum(m.net_sol) / sum(m.bought_sol) * 100, 1) AS return_pct,
    round(sum(m.net_sol) / count(), 2) AS net_sol_per_launch
FROM per_launch AS p
JOIN money AS m ON m.mint = p.mint
WHERE p.any_bought AND m.bought_sol > 0
GROUP BY how
ORDER BY how
