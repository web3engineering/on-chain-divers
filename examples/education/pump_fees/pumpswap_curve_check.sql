-- The curve itself: x * y = k, with no fee inside. The SOL side of the curve is the
-- pool reserve plus virtual_quote_reserves, a correction the pool keeps for fees
-- that sit in its vault. A buy of `tokens` costs
--   ceil(curve SOL * tokens / (pool tokens - tokens)).
-- The three prices are in lamports for one whole token (the token has 6 decimals).
SELECT
    pool_quote_token_reserves_before + virtual_quote_reserves AS curve_sol_before,
    swap_quote_amount AS curve_lamports,
    toUInt64(ceil(toFloat64(toUInt128(curve_sol_before) * base_token_amount)
                  / (pool_base_token_reserves_before - base_token_amount))) AS from_formula,
    round(curve_sol_before / pool_base_token_reserves_before * 1e6, 3)     AS price_before,
    round(swap_quote_amount / base_token_amount * 1e6, 3)                  AS price_on_curve,
    round(user_quote_amount / base_token_amount * 1e6, 3)                  AS price_paid,
    round((price_on_curve / price_before - 1) * 10000)                     AS price_impact_bps,
    round((price_paid / price_on_curve - 1) * 10000)                       AS fees_bps
FROM pumpswap_all_swaps
WHERE block_date_utc = '2026-12-23'
  AND signature = '2RWmFxwp9y6uH3wNHdghYpgACb6BMVdfRS3koScpnhHHUYbLXFY3JC6KVxkGqdvyxbpJXKGPygQXqrNLZxbUvvjY'
