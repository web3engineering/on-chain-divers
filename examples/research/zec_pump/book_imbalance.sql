-- Share of bids in the top 20 price levels, in dollars: bid_usd / (bid_usd + ask_usd), in 2-minute
-- bars before the ignition. 0.5 is a balanced book; above 0.5 more money waits to buy than to sell.
-- binance_perp_usual is the Binance perp average from 16:00 to 19:30 UTC, for comparison.
-- Binance publishes 20 levels only for the perp, so Binance spot is missing.
WITH
hl AS (
    SELECT coin AS book, block_time AS t,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), bids)) AS bid_usd,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), asks)) AS ask_usd
    FROM hl.l2_top20_verified
    WHERE coin IN ('ZEC', '@272') AND block_time BETWEEN '2026-12-22 19:30:00' AND '2026-12-22 19:54:00'
),
bn AS (
    SELECT 'binance' AS book, recv_time AS t,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), bids)) AS bid_usd,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), asks)) AS ask_usd
    FROM binance.depth20
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 16:00:00' AND '2026-12-22 19:54:00'
),
both AS (SELECT * FROM hl UNION ALL SELECT * FROM bn)
SELECT formatDateTime(toStartOfInterval(t, INTERVAL 2 MINUTE), '%H:%i') AS bar_utc,
    round(avgIf(bid_usd / (bid_usd + ask_usd), book = 'ZEC'), 2) AS hl_perp,
    round(avgIf(bid_usd / (bid_usd + ask_usd), book = '@272'), 2) AS hl_spot,
    round(avgIf(bid_usd / (bid_usd + ask_usd), book = 'binance'), 2) AS binance_perp,
    (SELECT round(avg(bid_usd / (bid_usd + ask_usd)), 2) FROM bn WHERE t < '2026-12-22 19:30:00') AS binance_perp_usual
FROM both
WHERE t >= '2026-12-22 19:30:00'
GROUP BY bar_utc
ORDER BY bar_utc
