-- One day of PumpSwap swaps in SOL pools, grouped by the fee rates written in each swap.
-- Rates are in basis points: 100 bps = 1%. A round trip is one buy and one sell.
SELECT
    lp_fee_basis_points             AS lp_bps,
    protocol_fee_basis_points       AS protocol_bps,
    coin_creator_fees_basis_points  AS creator_bps,
    cash_back_fees_basis_points     AS cashback_bps,
    lp_bps + protocol_bps + creator_bps + cashback_bps  AS total_bps,
    2 * total_bps / 100             AS round_trip_pct,
    uniqExact(pool)                 AS pools,
    count()                         AS swaps,
    round(sum(swap_quote_amount) / 1e9) AS volume_sol
FROM pumpswap_all_swaps
WHERE block_date_utc = '2026-12-22'
  AND quote_token = 'So11111111111111111111111111111111111111112'
GROUP BY lp_bps, protocol_bps, creator_bps, cashback_bps
ORDER BY swaps DESC
LIMIT 12
