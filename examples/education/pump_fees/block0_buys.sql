-- Buys in the slot where the coin was created pay the block 0 fee on top.
-- block0_fee is in lamports; divide by the curve amount to get the rate.
SELECT
    slot,
    tx_idx,
    signing_wallet,
    quote_coin_amount / 1e9                              AS curve_sol,
    block0_fee / 1e9                                     AS block0_fee_sol,
    round(block0_fee / quote_coin_amount * 10000)        AS block0_bps,
    round((ceil(quote_coin_amount * 95 / 10000) + block0_fee
           + ceil(quote_coin_amount * 30 / 10000)) / quote_coin_amount * 100, 2) AS all_pump_fees_pct
FROM pumpfun_v2_swaps
WHERE block_date_utc = '2026-12-22'
  AND failed = 0
  AND direction = 'buy'
  AND block0_fee > 0
  AND quote_coin = 'So11111111111111111111111111111111111111112'
ORDER BY quote_coin_amount DESC
LIMIT 5
