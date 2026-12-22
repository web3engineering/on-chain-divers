-- ZEC on four books, 15-minute bars, 22 December 2026 (UTC).
-- Close price and taker volume on Hyperliquid perp (ZEC), Hyperliquid spot (@272),
-- Binance USD-M perp and Binance spot.
WITH
hl AS (
    SELECT toStartOfInterval(block_time, INTERVAL 15 MINUTE) AS bar, coin,
        argMax(toFloat64(px), (block_number, tid)) AS close,
        sum(toFloat64(px * sz)) / 1e6 AS usd_m
    FROM hl.fills
    WHERE coin IN ('ZEC', '@272') AND crossed  -- one row per trade: the taker side
      AND block_time >= '2026-12-22 18:00:00' AND block_time < '2026-12-22 23:00:00'
    GROUP BY bar, coin
),
bn AS (
    SELECT toStartOfInterval(trade_time, INTERVAL 15 MINUTE) AS bar, market,
        argMax(toFloat64(px), agg_id) AS close,
        sum(toFloat64(px * qty)) / 1e6 AS usd_m
    FROM binance.agg_trades
    WHERE market IN ('usdm', 'spot') AND symbol = 'ZECUSDT'
      AND trade_time >= '2026-12-22 18:00:00' AND trade_time < '2026-12-22 23:00:00'
    GROUP BY bar, market
)
SELECT formatDateTime(p.bar, '%H:%i') AS bar_utc,
    p.close AS hl_perp, s.close AS hl_spot, bp.close AS binance_perp, bs.close AS binance_spot,
    round(p.usd_m, 1) AS hl_perp_usd_m, round(s.usd_m, 1) AS hl_spot_usd_m,
    round(bp.usd_m, 1) AS binance_perp_usd_m, round(bs.usd_m, 1) AS binance_spot_usd_m
FROM hl AS p
JOIN hl AS s ON s.bar = p.bar AND s.coin = '@272'
JOIN bn AS bp ON bp.bar = p.bar AND bp.market = 'usdm'
JOIN bn AS bs ON bs.bar = p.bar AND bs.market = 'spot'
WHERE p.coin = 'ZEC'
ORDER BY p.bar
