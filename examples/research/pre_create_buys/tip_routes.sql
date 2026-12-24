-- Which accounts the two wallets tip in their Pump.fun buys, 17 Dec to 24 Dec 2026 UTC.
-- Every top-level SOL transfer in a buy transaction is taken as a tip. An account that is in
-- our `landing_services` table gets the service name; the others are shown by address
-- (the eight accounts that start with "Bifr" are counted as one).
-- `pct_failed` is the share of those buys that failed; `pct_on_figment` is the share that
-- landed in blocks of the validators "Figment" and "Ledger by Figment".
WITH
    toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
    toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
    ['AgasPtDaFpC1b9Zuj2xG5CzppnnySEE6F59Yk9KszXzZ', 'E8fRwe9kbkZLYVMq218BAD5fuTqQQe2ukr97cDSwbNTE'] AS figment,
    buys AS (
        SELECT signing_wallet AS wallet, slot, tx_idx, max(failed) AS bad, any(top_level_transfers_json) AS transfers
        FROM pumpfun_v2_swaps
        WHERE block_time >= t_from AND block_time < t_to
          AND signing_wallet IN ('6Z91Dgiz9E44bMW11rQuMBjt1NwwPoQGXFNZieGfVtAb', 'HiDadYCi6sCoF5bh8XqXbP2zAmNK2c3cF9wfcD8vHNoc')
          AND direction = 'buy'
        GROUP BY wallet, slot, tx_idx
    ),
    tips AS (
        SELECT wallet, slot, bad, JSONExtractString(t, 'to') AS account, toUInt64OrZero(JSONExtractString(t, 'lamports')) AS lamports
        FROM buys ARRAY JOIN JSONExtractArrayRaw(transfers) AS t
    ),
    blocks AS (
        SELECT slot, trim(BOTH '\0' FROM toString(validator)) AS v
        FROM solana_blocks
        WHERE block_time >= t_from - INTERVAL 1 MINUTE AND block_time < t_to + INTERVAL 1 MINUTE
    )
SELECT
    concat(substring(t.wallet, 1, 4), '…') AS wallet,
    multiIf(s.service != '', s.service, lower(substring(t.account, 1, 4)) = 'bifr', 'Bifr… (8 accounts)', t.account) AS tipped,
    count() AS buys,
    round(median(t.lamports) / 1e9, 4) AS median_tip_sol,
    round(avg(t.bad) * 100) AS pct_failed,
    round(countIf(has(figment, k.v)) / count() * 100) AS pct_on_figment
FROM tips AS t
LEFT JOIN landing_services AS s ON s.address = t.account
LEFT JOIN blocks AS k ON k.slot = t.slot
GROUP BY wallet, tipped
HAVING buys >= 100
ORDER BY wallet, buys DESC
