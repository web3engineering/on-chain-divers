-- Was a bid-heavy Binance book a useful signal before? Every 2-minute bar of the ZEC perp from
-- 17 December 00:00 to 22 December 19:30 UTC (before this pump), grouped by the share of bids
-- in the top 20 levels, with the price move over the next 30 minutes.
WITH bars AS (
    SELECT toStartOfInterval(recv_time, INTERVAL 2 MINUTE) AS bar,
        avg(arraySum(arrayMap(x -> toFloat64(x.1 * x.2), bids))
            / (arraySum(arrayMap(x -> toFloat64(x.1 * x.2), bids)) + arraySum(arrayMap(x -> toFloat64(x.1 * x.2), asks)))) AS bid_share,
        argMax((toFloat64(bids[1].px) + toFloat64(asks[1].px)) / 2, recv_time) AS mid
    FROM binance.depth20
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-17 00:00:00' AND '2026-12-22 20:00:00'
    GROUP BY bar
),
with_future AS (
    SELECT bar, bid_share,
        (leadInFrame(mid, 15) OVER (ORDER BY bar ROWS BETWEEN CURRENT ROW AND 15 FOLLOWING) / mid - 1) * 1e4 AS next_30m_bps
    FROM bars
)
SELECT multiIf(bid_share < 0.35, 'a: under 0.35', bid_share < 0.5, 'b: 0.35-0.50', bid_share < 0.65, 'c: 0.50-0.65',
               bid_share < 0.75, 'd: 0.65-0.75', 'e: 0.75 and over') AS bid_share_bucket,
    count() AS bars,
    round(avg(next_30m_bps), 1) AS avg_next_30m_bps,
    round(countIf(next_30m_bps > 100) / count() * 100, 1) AS pct_up_over_1pct,
    round(countIf(next_30m_bps < -100) / count() * 100, 1) AS pct_down_over_1pct
FROM with_future
WHERE bar < '2026-12-22 19:30:00'
GROUP BY bid_share_bucket
ORDER BY bid_share_bucket
