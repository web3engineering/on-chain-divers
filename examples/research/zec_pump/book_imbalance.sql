-- Share of bids in the top 20 price levels, in dollars: bid_usd / (bid_usd + ask_usd).
-- 0.5 is a balanced book; above 0.5 more money waits to buy than to sell.
-- First row: the average from 16:00 to 19:30 UTC as a baseline. Then 2-minute bars up to the ignition.
-- Binance publishes 20 levels only for the perp, so Binance spot is missing.
WITH
hl AS (
    SELECT coin, block_time AS t,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), bids)) AS bid_usd,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), asks)) AS ask_usd
    FROM hl.l2_top20_verified
    WHERE coin IN ('ZEC', '@272') AND block_time BETWEEN '2026-12-22 16:00:00' AND '2026-12-22 19:56:00'
),
bn AS (
    SELECT recv_time AS t,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), bids)) AS bid_usd,
        arraySum(arrayMap(x -> toFloat64(x.1 * x.2), asks)) AS ask_usd
    FROM binance.depth20
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 16:00:00' AND '2026-12-22 19:56:00'
),
bars AS (
    SELECT if(t < '2026-12-22 19:30:00', 'baseline 16:00-19:30', formatDateTime(toStartOfInterval(t, INTERVAL 2 MINUTE), '%H:%i')) AS bar,
        coin AS book, bid_usd / (bid_usd + ask_usd) AS bid_share, bid_usd + ask_usd AS depth_usd
    FROM hl
    UNION ALL
    SELECT if(t < '2026-12-22 19:30:00', 'baseline 16:00-19:30', formatDateTime(toStartOfInterval(t, INTERVAL 2 MINUTE), '%H:%i')),
        'binance', bid_usd / (bid_usd + ask_usd), bid_usd + ask_usd
    FROM bn
)
SELECT bar AS bar_utc,
    round(avgIf(bid_share, book = 'ZEC'), 2) AS hl_perp_bid_share,
    round(avgIf(bid_share, book = '@272'), 2) AS hl_spot_bid_share,
    round(avgIf(bid_share, book = 'binance'), 2) AS binance_perp_bid_share,
    round(avgIf(depth_usd, book = 'ZEC') / 1e3) AS hl_perp_depth_usd_k,
    round(avgIf(depth_usd, book = 'binance') / 1e3) AS binance_perp_depth_usd_k
FROM bars
GROUP BY bar_utc
ORDER BY bar_utc = 'baseline 16:00-19:30' DESC, bar_utc
