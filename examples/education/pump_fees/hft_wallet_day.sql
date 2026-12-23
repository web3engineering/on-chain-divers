-- One fast-trading wallet on PumpSwap for one day (22 Dec 2026, SOL pools).
-- Only tokens where it sold what it bought are counted, so the result is in SOL only.
WITH
    per_token AS (
        SELECT
            base_token,
            count()                                              AS swaps,
            sumIf(base_token_amount, direction = 'B')            AS bought,
            sumIf(base_token_amount, direction = 'S')            AS sold,
            sum(swap_quote_amount)                               AS volume,
            sumIf(swap_quote_amount, direction = 'S')
              - sumIf(swap_quote_amount, direction = 'B')        AS before_fees,
            sum(lp_fee + protocol_fee + coin_creator_fees + cash_back_fees) AS pool_fees,
            sum(cash_back_fees)                                  AS cashback
        FROM pumpswap_all_swaps
        WHERE block_date_utc = '2026-12-22'
          AND signing_wallet = 'sssssv2ivFNk1ogpBnEkcijSHzvib5vKfhiJMhRT2NT'
          AND quote_token = 'So11111111111111111111111111111111111111112'
        GROUP BY base_token
        HAVING bought = sold
    ),
    per_tx AS (  -- network fee and tips are paid once per transaction
        SELECT
            signature,
            any(fee) AS network_fee,
            any(arraySum(x -> toUInt64OrZero(JSONExtractString(x, 'lamports')),
                         JSONExtractArrayRaw(top_level_transfers_json))) AS tips
        FROM pumpswap_all_swaps
        WHERE block_date_utc = '2026-12-22'
          AND signing_wallet = 'sssssv2ivFNk1ogpBnEkcijSHzvib5vKfhiJMhRT2NT'
          AND base_token IN (SELECT base_token FROM per_token)
        GROUP BY signature
    )
SELECT
    (SELECT sum(swaps) FROM per_token)                            AS swaps,
    round((SELECT sum(before_fees) FROM per_token) / 1e9, 1)      AS won_before_fees_sol,
    round((SELECT sum(pool_fees) FROM per_token) / 1e9, 1)        AS pool_fees_sol,
    round((SELECT sum(network_fee) FROM per_tx) / 1e9, 1)         AS network_fees_sol,
    round((SELECT sum(tips) FROM per_tx) / 1e9, 1)                AS tips_sol,
    round(won_before_fees_sol - pool_fees_sol - network_fees_sol - tips_sol, 1) AS left_sol,
    round(won_before_fees_sol / swaps * 1e9)                      AS won_per_swap_lamports,
    round(left_sol / swaps * 1e9)                                 AS left_per_swap_lamports
