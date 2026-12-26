-- PumpSwap pools by who made them, one hour of trades.
-- Pump.fun pools come from a migration off the bonding curve: the coin is the base and
-- SOL the quote, with the market-cap fee tiers. Anybody can also create a pool by hand.
-- Such pools pay a flat 0.25% LP fee and 0.05% protocol fee, and no creator fee.
-- Many of them are reversed: SOL is the base and a coin the quote. There 'B' means
-- buying SOL, and every amount and fee is in units of the coin.
-- round_trip: one transaction bought and sold in the same pool.
SELECT
    kind,
    uniqExact(pool)                         AS pools,
    sum(n)                                  AS swaps,
    uniqExact(wallet)                       AS wallets,
    round(100 * sumIf(n, round_trip) / swaps, 1) AS round_trip_swaps_pct
FROM (
    SELECT
        signature,
        pool,
        any(signing_wallet) AS wallet,
        multiIf(base_token = 'So11111111111111111111111111111111111111112', 'hand-made, reversed (SOL is the base)',
                lp_fee_basis_points = 25 AND protocol_fee_basis_points = 5 AND coin_creator_fees_basis_points = 0,
                    'hand-made, coin / quote',
                quote_token = 'So11111111111111111111111111111111111111112', 'Pump.fun, coin / SOL',
                'Pump.fun, coin / other quote') AS kind,
        count() AS n,
        countIf(direction = 'B') > 0 AND countIf(direction = 'S') > 0 AS round_trip
    FROM pumpswap_all_swaps
    WHERE block_date_utc = '2026-12-22' AND toHour(block_time) = 12
    GROUP BY signature, pool, kind
)
GROUP BY kind
ORDER BY swaps DESC
