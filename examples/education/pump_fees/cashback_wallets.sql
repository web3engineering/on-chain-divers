-- Cashback coins give the creator fee of each trade back to the trader who made it.
-- The wallets that got the most cashback on PumpSwap in one day, and how they trade.
SELECT
    signing_wallet,
    count()                                   AS swaps_on_cashback_coins,
    uniqExact(base_token)                     AS coins,
    round(sum(swap_quote_amount) / 1e9)       AS volume_sol,
    round(sum(cash_back_fees) / 1e9, 2)       AS cashback_sol,
    round(sum(lp_fee + protocol_fee) / 1e9, 2) AS other_pool_fees_sol
FROM pumpswap_all_swaps
WHERE block_date_utc = '2026-12-22'
  AND cash_back_fees > 0
GROUP BY signing_wallet
ORDER BY cashback_sol DESC
LIMIT 8
