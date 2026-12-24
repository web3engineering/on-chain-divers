-- Every Pump.fun transaction on one token in the slot where it was created, in block order.
-- `failed = 1` rows above the create are buys of a token that did not exist yet.
-- The wallet we follow is 6Z91…VtAb.
WITH
    '5QRdxTwcDfjzuCC8ZV43mDEAn1UHFmfN4J9CDmNvpump' AS token,
    (SELECT (slot, tx_idx) FROM pumpfun_token_creation
     WHERE block_time >= toDateTime('2026-12-17 00:00:00', 'UTC') AND mint = token LIMIT 1) AS created
SELECT
    tx_idx,
    signing_wallet AS wallet,
    multiIf(tx_idx = created.2, 'create + buy', tx_idx < created.2, 'buy BEFORE create', 'buy') AS what,
    max(failed) AS failed,
    round(sum(quote_coin_amount) / 1e9, 3) AS sol,
    round((any(fee) - 5000 * any(num_signatures)) / 1e9, 5) AS priority_fee_sol
FROM pumpfun_v2_swaps
WHERE block_date_utc >= '2026-12-17' AND base_coin = token AND slot = created.1
GROUP BY tx_idx, signing_wallet
ORDER BY tx_idx
