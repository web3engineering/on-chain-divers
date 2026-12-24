-- Wallets that try to buy a Pump.fun token BEFORE its create transaction: up to 50 slots
-- ahead of it, or earlier in the same block. Such a buy always fails. The creator's own
-- wallet is left out, and so are wallets seen on fewer than three creators (launch teams).
-- Window: 17 Dec to 24 Dec 2026 UTC.
WITH
    toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
    toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
    launches AS (
        SELECT mint, slot AS cslot, tx_idx AS cidx, creator
        FROM pumpfun_token_creation
        WHERE block_time >= t_from AND block_time < t_to
    ),
    early AS (
        SELECT b.base_coin AS mint, b.signing_wallet AS wallet, any(l.creator) AS creator, count() AS attempts
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin
        WHERE b.block_time >= t_from - INTERVAL 1 MINUTE AND b.block_time < t_to
          AND b.direction = 'buy'
          AND b.slot >= l.cslot - 50
          AND (b.slot < l.cslot OR (b.slot = l.cslot AND b.tx_idx < l.cidx))
          AND b.signing_wallet != l.creator
        GROUP BY mint, wallet
    )
SELECT
    wallet,
    count() AS launches_bought_before_create,
    uniqExact(creator) AS creators,
    sum(attempts) AS failed_attempts,
    round(count() / (SELECT uniqExact(mint) FROM early) * 100, 1) AS pct_of_such_launches
FROM early
GROUP BY wallet
HAVING creators >= 3
ORDER BY launches_bought_before_create DESC
LIMIT 12
