-- Launches split by the tool that built the create, with and without a Hello Moon tip.
-- 17 Dec to 24 Dec 2026 UTC. The eight largest tools on each side are shown.
-- A tool is recognised by three things it puts into every create: the transaction version,
-- the compute-unit limit it asks for, and the account it pays its own fee to (the first SOL
-- transfer in the create that does not go to a landing service; accounts that start with
-- "noz" are Nozomi tip accounts and are skipped too).
-- For each tool: how many launches per 1,000 had a buy BEFORE the create, and how many had a
-- buy that reached our shred receiver no later than 2 ms AFTER it.
-- Two things are left out so that a launch team's own wallets do not count:
--   * the four transactions right behind the create: a bundle is at most five transactions,
--     so those places can belong to the creator's own bundle;
--   * every wallet that has not bought before the create on at least ten different creators
--     during the week: one or two early buys can be the creator's friend.
-- Mayhem-mode launches are left out.
WITH
    toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
    toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
    (SELECT groupArray(address) FROM landing_services WHERE service = 'Hello Moon') AS hello_moon,
    (SELECT groupArray(address) FROM landing_services) AS any_service,
    launches AS (
        SELECT mint, slot AS cslot, tx_idx AS cidx, creator,
            arrayMap(t -> JSONExtractString(t, 'to'), JSONExtractArrayRaw(top_level_transfers_json)) AS paid_to,
            hasAny(paid_to, hello_moon) AS via_hello_moon,
            arrayFilter(a -> NOT has(any_service, a) AND NOT startsWith(a, 'noz'), paid_to) AS fee_to,
            concat('v', toString(transaction_version), ', CU limit ', toString(provided_gas_limit), ', fee to ',
                   if(empty(fee_to), 'nobody', concat(substring(fee_to[1], 1, 6), '…'))) AS tool
        FROM pumpfun_token_creation
        WHERE block_time >= t_from AND block_time < t_to AND mayhem_mode = 0
    ),
    buys AS (
        SELECT b.base_coin AS mint, b.signing_wallet AS wallet, b.slot AS slot, b.tx_idx AS tx_idx,
            any(l.creator) AS creator, any(l.cslot) AS cslot, any(l.cidx) AS cidx
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin
        WHERE b.block_time >= t_from - INTERVAL 1 MINUTE AND b.block_time < t_to
          AND b.direction = 'buy'
          AND b.slot >= l.cslot - 50 AND b.slot <= l.cslot
          AND b.signing_wallet != l.creator
          AND NOT (b.slot = l.cslot AND b.tx_idx = l.cidx)
        GROUP BY mint, wallet, slot, tx_idx
    ),
    front_runners AS (
        SELECT wallet FROM buys
        WHERE slot < cslot OR tx_idx < cidx
        GROUP BY wallet HAVING uniqExact(creator) >= 10
    ),
    theirs AS (SELECT * FROM buys WHERE wallet IN (SELECT wallet FROM front_runners)),
    seen AS (
        SELECT toUInt32(slot) AS slot, toUInt16(tx_idx) AS tx_idx, min(ts) AS seen_at
        FROM indexer3_tx_timestamps_shreds_reflow_fra
        WHERE ts >= t_from - INTERVAL 1 MINUTE AND ts < t_to + INTERVAL 1 MINUTE
          AND (slot, tx_idx) GLOBAL IN (
              SELECT toUInt64(slot), toUInt32(tx_idx) FROM theirs WHERE slot = cslot AND tx_idx > cidx + 4
              UNION DISTINCT
              SELECT toUInt64(cslot), toUInt32(cidx) FROM theirs WHERE slot = cslot AND tx_idx > cidx + 4)
        GROUP BY slot, tx_idx
    ),
    before AS (SELECT DISTINCT mint FROM theirs WHERE slot < cslot OR tx_idx < cidx),
    right_after AS (
        SELECT DISTINCT a.mint AS mint
        FROM theirs AS a
        JOIN seen AS s ON s.slot = a.slot AND s.tx_idx = a.tx_idx
        JOIN seen AS c ON c.slot = a.cslot AND c.tx_idx = a.cidx
        WHERE a.slot = a.cslot AND a.tx_idx > a.cidx + 4 AND dateDiff('microsecond', c.seen_at, s.seen_at) <= 2000
    )
SELECT
    if(via_hello_moon, 'Hello Moon', 'not Hello Moon') AS route,
    tool,
    count() AS launches,
    uniqExact(creator) AS creators,
    round(count() / sum(count()) OVER (PARTITION BY route) * 100, 1) AS pct_of_route,
    round(countIf(mint IN (SELECT mint FROM before)) / count() * 1000, 1) AS bought_before_per_1000,
    round(countIf(mint IN (SELECT mint FROM right_after)) / count() * 1000, 1) AS bought_right_after_per_1000
FROM launches
GROUP BY route, tool
ORDER BY route DESC, launches DESC
LIMIT 8 BY route
