-- Where every lamport of four PumpSwap trades went, one row per part, with the column
-- that holds it. Four kinds of trade: a v1 buy, a v2 buy of the same coin two minutes
-- later, a sell of a cashback coin and a buy of a Holder Rewards coin.
-- v1 instructions pay the protocol and creator fees out in the trade. v2 instructions
-- (protocol_fee_recipient = 1111...) leave them in the pool's SOL vault until a sweep;
-- fees_retained_in_pool is that amount. The buyback part always leaves at once.
WITH trades AS (
    SELECT
        multiIf(instruction_type = 'buy', '1. v1 buy',
                instruction_type = 'buy_v2', '2. v2 buy, same coin',
                cash_back_fees > 0, '3. cashback coin, sell',
                '4. Holder Rewards coin, buy') AS trade,
        *,
        protocol_fee_recipient = '11111111111111111111111111111111' AS kept_in_pool,
        base_token IN (SELECT trim(BOTH '\0' FROM toString(mint))
                       FROM pumpfun_token_creation WHERE is_holder_reward = 1) AS holder_rewards_coin
    FROM pumpswap_all_swaps
    WHERE block_date_utc = '2026-12-23'
      AND signature IN (
        'yL6XF9PhyqPhEWz7BE9nMj7jTj5jrNxU6zyRECxuBNYVXHovbwKAfsfMAkmdbyJA87FZxBR1maQRNW7sjHEwr7A',
        '4M5n8n5qXNgxKCYBhFG74D4khcfaQAcFhL24uUBFSJUXW2snCHc35fQxNm5jUe5LsZoVgrKrNNoM8AaRZzDppUhf',
        '5cTd6dhvLatzT7WSSr5CVPJ1QMoU7nzS3dwvt2yL2ER1Ky8HBbRtqyYVPtAeL3naRP2z35f9E4Uu2cBZVvepkBW6',
        '3txwQ9upHRKmRArSCL95MCcQc1qCDXQ4wTy4GQtM7nfwCaSid9JgjmSX1dfUQzmBuFdDg6R91nFttFvkbVUedRpj')
)
SELECT trade, direction, p.1 AS part, p.2 AS column, p.3 AS lamports, p.4 AS goes_to, p.5 AS paid
FROM trades
ARRAY JOIN [
    ('trader total',  'user_quote_amount',  user_quote_amount, 'trader', ''),
    ('curve price',   'swap_quote_amount',  swap_quote_amount, 'curve',  ''),
    ('LP fee',        'lp_fee',             lp_fee,            'pool (LP)', 'stays in the pool'),
    ('protocol fee',  'protocol_fee - buy_back_fees', toUInt64(protocol_fee - buy_back_fees), 'Pump.fun',
        if(kept_in_pool, 'after a sweep', 'in the trade')),
    ('buyback',       'buy_back_fees',      buy_back_fees,     'buyback', 'in the trade'),
    ('creator fee',   'coin_creator_fees',  coin_creator_fees, if(holder_rewards_coin, 'holders', 'creator'),
        if(kept_in_pool, 'after a sweep', 'in the trade')),
    ('cashback',      'cash_back_fees',     cash_back_fees,    'trader (cashback)', 'in the trade')
] AS p
WHERE p.3 > 0
ORDER BY trade
