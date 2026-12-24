-- Does wallet 6Z91…VtAb pick launches by the landing service the creator tipped?
-- 17 Dec to 24 Dec 2026 UTC. "Sniped" = the wallet has a buy attempt on the token, failed or
-- not, from 50 slots before the create to one slot after it.
-- If the service did not matter, `pct_of_sniped` would equal `pct_of_launches` and
-- `sniped_per_1000` would be the same in every row.
-- The first block is every launch. The wallet never touches Mayhem-mode launches or launches
-- without a creator buy, so the second block repeats the count without them.
WITH
    toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
    toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
    (SELECT groupArray(address) FROM landing_services WHERE service = 'Hello Moon') AS hello_moon,
    (SELECT groupArray(address) FROM landing_services WHERE service = 'Helius') AS helius,
    (SELECT groupArray(address) FROM landing_services) AS any_service,
    launches AS (
        SELECT mint, slot AS cslot, mayhem_mode = 0 AND bundled_buys_count > 0 AS comparable,
            arrayMap(t -> JSONExtractString(t, 'to'), JSONExtractArrayRaw(top_level_transfers_json)) AS paid_to,
            multiIf(hasAny(paid_to, hello_moon), 'Hello Moon', hasAny(paid_to, helius), 'Helius',
                    hasAny(paid_to, any_service), 'other service', 'no tip') AS service
        FROM pumpfun_token_creation
        WHERE block_time >= t_from AND block_time < t_to
    ),
    sniped AS (
        SELECT DISTINCT b.base_coin AS mint
        FROM pumpfun_v2_swaps AS b
        JOIN launches AS l ON l.mint = b.base_coin
        WHERE b.block_time >= t_from - INTERVAL 1 MINUTE AND b.block_time < t_to
          AND b.signing_wallet = '6Z91Dgiz9E44bMW11rQuMBjt1NwwPoQGXFNZieGfVtAb'
          AND b.direction = 'buy'
          AND b.slot >= l.cslot - 50 AND b.slot <= l.cslot + 1
    ),
    tagged AS (
        SELECT arrayJoin(if(comparable, ['all launches', 'not Mayhem, with a creator buy'], ['all launches'])) AS base,
            service, mint IN (SELECT mint FROM sniped) AS hit
        FROM launches
    )
SELECT
    base,
    service AS creator_tipped,
    count() AS launches,
    round(count() / sum(count()) OVER (PARTITION BY base) * 100, 1) AS pct_of_launches,
    countIf(hit) AS sniped,
    round(countIf(hit) / sum(countIf(hit)) OVER (PARTITION BY base) * 100, 1) AS pct_of_sniped,
    round(countIf(hit) / count() * 1000, 1) AS sniped_per_1000
FROM tagged
GROUP BY base, service
ORDER BY base, launches DESC
