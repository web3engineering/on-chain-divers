-- Pump.fun coins can be priced in another token instead of SOL. When that token charges
-- its own transfer fee, every trade pays it, and quote_transfer_fee records the amount.
SELECT
    quote_coin,
    count()                                                         AS trades,
    uniqExact(base_coin)                                            AS coins_priced_in_it,
    round(avg(quote_transfer_fee / quote_coin_amount) * 10000)      AS transfer_fee_bps,
    toDate(min(block_time), 'UTC')                                  AS first_seen
FROM pumpfun_v2_swaps
WHERE block_date_utc BETWEEN '2026-12-16' AND '2026-12-22'
  AND failed = 0
  AND quote_transfer_fee > 0
GROUP BY quote_coin
ORDER BY trades DESC
LIMIT 8
