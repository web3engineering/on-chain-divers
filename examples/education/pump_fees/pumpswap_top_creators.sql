-- Who earned the most creator fees on PumpSwap in one day, in SOL pools.
-- coin_creator is the account the creator fee is paid to. It is often a person, but it
-- can also be a platform or a fee-sharing setup that launches many coins.
-- On v2 instructions the fee waits in the pool's vault until a sweep: waiting_sol.
-- On a Holder Rewards coin the fee goes to the holders, not to the creator.
-- On a cashback coin coin_creator_fees is 0: the fee is cash_back_fees and goes to the trader.
SELECT
    coin_creator,
    uniqExact(base_token)                                           AS coins,
    count()                                                         AS swaps,
    round(sum(swap_quote_amount) / 1e9)                             AS volume_sol,
    round(sum(coin_creator_fees) / 1e9, 2)                          AS creator_fees_sol,
    round(sumIf(coin_creator_fees, fees_retained_in_pool > 0) / 1e9, 2) AS waiting_sol,
    max(base_token IN (SELECT trim(BOTH '\0' FROM toString(mint))
                       FROM pumpfun_token_creation WHERE is_holder_reward = 1)) AS holder_rewards_coin
FROM pumpswap_all_swaps
WHERE block_date_utc = '2026-12-22'
  AND quote_token = 'So11111111111111111111111111111111111111112'
  AND coin_creator_fees > 0
GROUP BY coin_creator
ORDER BY creator_fees_sol DESC
LIMIT 10
