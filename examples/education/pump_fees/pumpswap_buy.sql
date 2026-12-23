-- One PumpSwap buy, line by line. All SOL amounts are in lamports.
-- Every fee is a share of swap_quote_amount, rounded up.
SELECT line.1 AS item, line.2 AS amount, line.3 AS check
FROM (
  SELECT arrayJoin([
        ('pool SOL before',                 pool_quote_token_reserves_before, ''),
        ('pool tokens before',              pool_base_token_reserves_before, ''),
        ('tokens bought',                   base_token_amount, 'pool tokens before - after'),
        ('SOL priced on the curve',         swap_quote_amount, ''),
        ('LP fee, 20 bps',                  lp_fee, if(lp_fee = ceil(swap_quote_amount * 20 / 10000), 'ok', 'differs')),
        ('protocol fee, 5 bps',             protocol_fee, if(protocol_fee = ceil(swap_quote_amount * 5 / 10000), 'ok', 'differs')),
        ('  of it: buyback',                buy_back_fees, ''),
        ('creator fee, 75 bps',             coin_creator_fees, if(coin_creator_fees = ceil(swap_quote_amount * 75 / 10000), 'ok', 'differs')),
        ('buyer paid',                      user_quote_amount,
            if(user_quote_amount = swap_quote_amount + lp_fee + protocol_fee + coin_creator_fees, 'ok: curve + three fees', 'differs')),
        ('pool SOL after',                  pool_quote_token_reserves_after,
            if(pool_quote_token_reserves_after = pool_quote_token_reserves_before + swap_quote_amount + lp_fee, 'ok: before + curve + LP fee', 'differs')),
        ('pool tokens after',               pool_base_token_reserves_after, '')
    ]) AS line
  FROM pumpswap_all_swaps
  WHERE block_date_utc = '2026-12-23'
    AND signature = '2RWmFxwp9y6uH3wNHdghYpgACb6BMVdfRS3koScpnhHHUYbLXFY3JC6KVxkGqdvyxbpJXKGPygQXqrNLZxbUvvjY'
)
