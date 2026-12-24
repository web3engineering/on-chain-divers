-- Launches bought before their create, per 1,000 launches, by how many buys the creator
-- packed into the create transaction and by what the create tipped. 17 Dec to 24 Dec 2026 UTC.
-- A create with two or more buys is a bundled launch: several wallets of the launch team buy
-- in the same transaction. The count of buys is a property of the launch tool, the tip is a
-- property of the route. As before, the creator and wallets seen on fewer than three
-- creators are not counted.
WITH
    toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
    toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
    (SELECT groupArray(address) FROM landing_services WHERE service = 'Hello Moon') AS hello_moon,
    (SELECT groupArray(address) FROM landing_services) AS any_service,
    launches AS (
        SELECT mint, slot AS cslot, tx_idx AS cidx, creator, least(bundled_buys_count, 4) AS buys,
            arrayMap(t -> JSONExtractString(t, 'to'), JSONExtractArrayRaw(top_level_transfers_json)) AS paid_to,
            multiIf(hasAny(paid_to, hello_moon), 'Hello Moon',
                    hasAny(paid_to, any_service), 'other tip services', 'no tip') AS service
        FROM pumpfun_token_creation
        WHERE block_time >= t_from AND block_time < t_to AND mayhem_mode = 0
    ),
    early AS (
        SELECT b.base_coin AS mint, b.signing_wallet AS wallet, any(l.creator) AS creator
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin
        WHERE b.block_time >= t_from - INTERVAL 1 MINUTE AND b.block_time < t_to
          AND b.direction = 'buy'
          AND b.slot >= l.cslot - 50
          AND (b.slot < l.cslot OR (b.slot = l.cslot AND b.tx_idx < l.cidx))
          AND b.signing_wallet != l.creator
        GROUP BY mint, wallet
    ),
    regulars AS (SELECT wallet FROM early GROUP BY wallet HAVING uniqExact(creator) >= 3),
    hit AS (SELECT DISTINCT mint FROM early WHERE wallet IN (SELECT wallet FROM regulars))
SELECT
    multiIf(buys = 0, 'no buy', buys = 1, '1 buy', buys = 2, '2 buys', buys = 3, '3 buys', '4 or more') AS buys_in_create,
    service AS creator_tipped,
    count() AS launches,
    countIf(mint IN (SELECT mint FROM hit)) AS bought_before_create,
    round(countIf(mint IN (SELECT mint FROM hit)) / count() * 1000, 1) AS per_1000,
    any(buys) AS row,
    multiIf(service = 'Hello Moon', 0, service = 'other tip services', 1, 2) AS column
FROM launches
GROUP BY buys_in_create, service
ORDER BY row DESC, column
