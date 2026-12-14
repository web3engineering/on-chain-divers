-- Slot 481107434, built by a BAM leader, as our Frankfurt shred receiver saw it.
-- ms = time since the first transaction of the slot arrived.
-- A new auction starts where no transaction arrived for 10 ms or more.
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
numbered AS (
    SELECT tx_idx, ms, 1 + sum(new_auction) OVER (ORDER BY tx_idx ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS auction
    FROM gaps
)
SELECT
    auction,
    round(min(ms), 1) AS first_ms,
    round(max(ms), 1) AS last_ms,
    count() AS transactions,
    min(tx_idx) AS first_tx_idx,
    max(tx_idx) AS last_tx_idx
FROM numbered
GROUP BY auction
ORDER BY auction
