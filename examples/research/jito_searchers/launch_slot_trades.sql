-- Every Pump.fun buy of Banter (H4hub…) in slot 481107434, the slot it was created in,
-- with the auction it landed in, its arrival time, its priority fee and its Jito tip.
-- tip_next_tx: a tip paid by the very next transaction, which is how a bundle ends.
WITH arrivals AS (
    SELECT tx_idx, dateDiff('microsecond', min(ts) OVER (), ts) / 1000 AS ms
    FROM indexer3_tx_timestamps_shreds_reflow_fra
    WHERE slot = 481107434
),
gaps AS (
    SELECT tx_idx, ms,
        if(ms - lagInFrame(ms, 1, ms) OVER (ORDER BY tx_idx ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) >= 10, 1, 0) AS new_auction
    FROM arrivals
),
auctions AS (
    SELECT tx_idx, ms, 1 + sum(new_auction) OVER (ORDER BY tx_idx ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS auction
    FROM gaps
),
created AS (
    SELECT tx_idx
    FROM pumpfun_token_creation
    WHERE block_time >= '2026-12-13 00:00:00' AND slot = 481107434
      AND mint = 'H4hubrqmra8DsHGRgmeZsMbWQqkkAdc55T43FLLzZsv9'
),
tips AS (
    SELECT tx_idx, sum(amount) AS tip
    FROM jito_tips
    WHERE block_date_utc = '2026-12-13' AND slot = 481107434
    GROUP BY tx_idx
)
SELECT
    s.tx_idx AS tx_idx,
    a.auction AS auction,
    round(a.ms, 2) AS ms,
    s.signing_wallet AS wallet,
    multiIf(s.tx_idx IN (SELECT tx_idx FROM created), 'create', s.failed = 1, 'failed buy', 'buy') AS what,
    round(s.quote_coin_amount / 1e9, 3) AS sol,
    s.provided_gas_fee AS priority_micro_lamports_per_cu,
    t0.tip AS tip_same_tx,
    t1.tip AS tip_next_tx
FROM pumpfun_v2_swaps AS s
LEFT JOIN auctions AS a ON a.tx_idx = s.tx_idx
LEFT JOIN tips AS t0 ON t0.tx_idx = s.tx_idx
LEFT JOIN tips AS t1 ON t1.tx_idx = s.tx_idx + 1
WHERE s.block_date_utc = '2026-12-13'
  AND s.slot = 481107434
  AND s.base_coin = 'H4hubrqmra8DsHGRgmeZsMbWQqkkAdc55T43FLLzZsv9'
ORDER BY s.tx_idx
