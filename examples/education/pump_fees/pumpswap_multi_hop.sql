-- One multi_hop_swap: SOL -> coin A -> coin B in one instruction. Each pool the route
-- passes is its own row, numbered by `hop`. On a buy hop the trader pays
-- user_quote_amount in the pool's quote token and gets base_token_amount of its base.
-- The coins of hop 1 go straight into the pool of hop 2: what hop 1 gives out is
-- exactly what hop 2 is paid. Amounts are in whole tokens.
WITH route AS (
    SELECT * FROM pumpswap_all_swaps
    WHERE block_date_utc = '2026-12-23'
      AND signature = '2ZHV8BoW9Jcsgv5wmtQmpmUryg9fgssfiLWnsCupHKQ3sEJCxbMPHkGKwJ5LDVe9MSAaXFNKWEj4b6VYiKjzaBox'
)
SELECT
    hop,
    pool,
    if(quote_token = 'So11111111111111111111111111111111111111112', 'SOL', quote_token) AS pays_token,
    user_quote_amount / pow(10, if(pays_token = 'SOL', 9, q.decimals)) AS pays,
    base_token AS gets_token,
    base_token_amount / pow(10, b.decimals) AS gets,
    round(100 * (user_quote_amount - swap_quote_amount) / swap_quote_amount, 2) AS fees_pct,
    if(hop = max(hop) OVER (), 'last hop',
       if(base_token_amount = leadInFrame(user_quote_amount) OVER w, 'ok: all of it pays hop ' || toString(hop + 1), 'differs')) AS check
FROM route
LEFT JOIN (SELECT mint, decimals FROM solana_token_supply WHERE mint IN (SELECT base_token FROM route)) AS b ON b.mint = base_token
LEFT JOIN (SELECT mint, decimals FROM solana_token_supply WHERE mint IN (SELECT quote_token FROM route)) AS q ON q.mint = quote_token
WINDOW w AS (ORDER BY hop ROWS BETWEEN CURRENT ROW AND 1 FOLLOWING)
ORDER BY hop
