-- One PumpSwap sell in the same pool. On a sell the fees are taken out of the SOL
-- that leaves the curve: the LP fee stays in the pool, the rest is paid away.
SELECT line.1 AS item, line.2 AS amount, line.3 AS check
FROM (
  SELECT arrayJoin([
        ('pool SOL before',                 pool_quote_token_reserves_before, ''),
        ('pool tokens before',              pool_base_token_reserves_before, ''),
        ('tokens sold',                     base_token_amount, 'pool tokens after - before'),
        ('SOL priced on the curve',         swap_quote_amount, ''),
        ('LP fee, 20 bps',                  lp_fee, ''),
        ('protocol fee, 5 bps',             protocol_fee, ''),
        ('creator fee, 75 bps',             coin_creator_fees, ''),
        ('seller received',                 user_quote_amount,
            if(user_quote_amount = swap_quote_amount - lp_fee - protocol_fee - coin_creator_fees, 'ok: curve - three fees', 'differs')),
        ('pool SOL after',                  pool_quote_token_reserves_after,
            if(pool_quote_token_reserves_after = pool_quote_token_reserves_before - swap_quote_amount + lp_fee, 'ok: before - curve + LP fee', 'differs')),
        ('pool tokens after',               pool_base_token_reserves_after, '')
    ]) AS line
  FROM pumpswap_all_swaps
  WHERE block_date_utc = '2026-12-23'
    AND signature = 'j2u9YFXfLU5Z451KzZW7whH42P4z6ZiwrJ7bJDwcDwPgy2ZLC9gavT4um1K5CDsu5potkuYEjbWtLj2oAtXTKLU'
)
