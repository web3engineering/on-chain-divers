-- One day of bonding-curve trades: how many carry each kind of extra fee.
SELECT
    count()                          AS trades,
    countIf(holder_rewards > 0)      AS on_holder_reward_coins,
    countIf(block0_fee > 0)          AS with_block0_fee,
    countIf(quote_transfer_fee > 0)  AS with_token_transfer_fee,
    countIf(quote_coin != 'So11111111111111111111111111111111111111112') AS not_priced_in_sol
FROM pumpfun_v2_swaps
WHERE block_date_utc = '2026-12-22'
  AND failed = 0
