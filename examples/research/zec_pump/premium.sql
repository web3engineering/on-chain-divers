-- Median premium of one book over another, sampled every second, in 15-minute bars.
-- Mid = (best bid + best ask) / 2. Positive hl_perp_vs_binance_perp: Hyperliquid perp is dearer.
WITH
grid AS (
    SELECT toDateTime64('2026-12-22 18:00:00', 3, 'UTC') + toIntervalSecond(number) AS t, 1 AS k
    FROM numbers(5 * 3600)
),
hl_perp AS (
    SELECT 1 AS k, block_time AS t, (toFloat64(bids[1].px) + toFloat64(asks[1].px)) / 2 AS mid
    FROM hl.l2_top20_verified
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:55:00' AND '2026-12-22 23:00:00'
),
hl_spot AS (
    SELECT 1 AS k, block_time AS t, (toFloat64(bids[1].px) + toFloat64(asks[1].px)) / 2 AS mid
    FROM hl.l2_top20_verified
    WHERE coin = '@272' AND block_time BETWEEN '2026-12-22 17:55:00' AND '2026-12-22 23:00:00'
),
bn_perp AS (
    SELECT 1 AS k, recv_time AS t, (toFloat64(bid_px) + toFloat64(ask_px)) / 2 AS mid
    FROM binance.book_ticker
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 17:55:00' AND '2026-12-22 23:00:00'
),
bn_spot AS (
    SELECT 1 AS k, recv_time AS t, (toFloat64(bid_px) + toFloat64(ask_px)) / 2 AS mid
    FROM binance.book_ticker
    WHERE market = 'spot' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 17:55:00' AND '2026-12-22 23:00:00'
)
SELECT formatDateTime(toStartOfInterval(g.t, INTERVAL 15 MINUTE), '%H:%i') AS bar_utc,
    round(avg(bn_spot.mid), 2) AS binance_spot_mid,
    round(median(hl_perp.mid / bn_perp.mid - 1) * 1e4, 1) AS hl_perp_vs_binance_perp_bps,
    round(median(hl_spot.mid / hl_perp.mid - 1) * 1e4, 1) AS hl_spot_vs_hl_perp_bps,
    round(median(hl_spot.mid / bn_spot.mid - 1) * 1e4, 1) AS hl_spot_vs_binance_spot_bps,
    round(median(bn_perp.mid / bn_spot.mid - 1) * 1e4, 1) AS binance_perp_vs_spot_bps
FROM grid AS g
ASOF LEFT JOIN hl_perp ON g.k = hl_perp.k AND g.t >= hl_perp.t
ASOF LEFT JOIN hl_spot ON g.k = hl_spot.k AND g.t >= hl_spot.t
ASOF LEFT JOIN bn_perp ON g.k = bn_perp.k AND g.t >= bn_perp.t
ASOF LEFT JOIN bn_spot ON g.k = bn_spot.k AND g.t >= bn_spot.t
GROUP BY bar_utc
ORDER BY bar_utc
