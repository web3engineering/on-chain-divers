-- Pools where liquidity providers earned the most in one day, per SOL of liquidity.
-- lp_fee stays in the pool and belongs to the LP tokens in proportion. Anybody can
-- deposit into any PumpSwap pool and get LP tokens, so this yield is open to all.
-- (In a pool made by a migration from the bonding curve, the migration's LP tokens are
-- burned: most of its LP fee stays in the pool for good and is paid to nobody.)
-- TVL: both sides of the pool, twice its average SOL reserve over the day.
-- The yield is before the price move: an LP holds the coin, and the coin can fall.
SELECT
    pool,
    any(base_token)                                         AS coin,
    count()                                                 AS swaps,
    round(sum(swap_quote_amount) / 1e9)                     AS volume_sol,
    max(lp_fee_basis_points)                                AS max_lp_bps,
    round(sum(lp_fee) / 1e9, 2)                             AS lp_fees_sol,
    round(2 * avg(pool_quote_token_reserves_after) / 1e9)   AS tvl_sol,
    round(100 * lp_fees_sol / tvl_sol, 2)                   AS lp_yield_pct,
    round(100 * (argMax(swap_quote_amount / base_token_amount, (slot, tx_idx, ix_idx))
               / argMin(swap_quote_amount / base_token_amount, (slot, tx_idx, ix_idx)) - 1)) AS price_move_pct
FROM pumpswap_all_swaps
WHERE block_date_utc = '2026-12-22'
  AND quote_token = 'So11111111111111111111111111111111111111112'
  AND base_token_amount > 0
GROUP BY pool
HAVING tvl_sol >= 200
ORDER BY lp_yield_pct DESC
LIMIT 10
