-- Buy attempts on a Pump.fun token that land BEFORE the token exists (up to 50 slots
-- ahead of the create, or earlier in the same slot). They always fail, but they show
-- that the buyer knew the mint address while the create was still in flight.
-- Grouped by the landing service the creator paid in the create transaction.
-- Window: 24 hours from 12 Dec 2026 12:00 UTC.
WITH
    launches AS (
        SELECT mint, slot AS cslot, tx_idx AS cidx,
            arrayMap(t -> JSONExtractString(t, 'to'), JSONExtractArrayRaw(top_level_transfers_json)) AS paid_to
        FROM pumpfun_token_creation
        WHERE block_time >= toDateTime('2026-12-12 12:00:00', 'UTC')
          AND block_time < toDateTime('2026-12-13 12:00:00', 'UTC')
    ),
    services AS (
        SELECT l.mint AS mint, arraySort(arrayFilter(x -> x != '', groupUniqArray(s.service))) AS paid,
            if(empty(paid), 'none', arrayStringConcat(paid, '+')) AS service
        FROM (SELECT mint, arrayJoin(if(empty(paid_to), [''], paid_to)) AS to FROM launches) AS l
        LEFT JOIN landing_services AS s ON s.address = l.to
        GROUP BY l.mint
    ),
    early AS (
        SELECT b.base_coin AS mint, count() AS attempts, groupUniqArray(b.signing_wallet) AS wallets
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin
        WHERE b.block_time >= toDateTime('2026-12-12 11:50:00', 'UTC')
          AND b.block_time < toDateTime('2026-12-13 12:00:00', 'UTC')
          AND b.direction = 'buy'
          AND b.slot >= l.cslot - 50
          AND (b.slot < l.cslot OR (b.slot = l.cslot AND b.tx_idx < l.cidx))
        GROUP BY b.base_coin
    )
SELECT
    s.service AS create_sent_via,
    count() AS launches,
    round(count() / sum(count()) OVER () * 100, 1) AS pct_of_launches,
    countIf(e.attempts > 0) AS launches_bought_before_create,
    round(countIf(e.attempts > 0) / sum(countIf(e.attempts > 0)) OVER () * 100, 1) AS pct_of_those,
    sum(e.attempts) AS failed_early_attempts,
    length(groupUniqArrayArray(e.wallets)) AS wallets_trying_early
FROM services AS s
LEFT JOIN early AS e ON e.mint = s.mint
GROUP BY s.service
HAVING launches >= 100
ORDER BY launches DESC
