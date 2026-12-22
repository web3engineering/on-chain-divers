-- Which book moved first? The first trade at 606 or higher (0.2% above the 19:52 price of ~604.7)
-- on each venue after 19:53:00 UTC.
-- Hyperliquid time is the block timestamp; our node receives each block about 1.1 s later.
-- Binance time is the exchange's trade time; recv_time is when our capture next to the node got it.
SELECT * FROM (
SELECT 'Binance perp' AS venue, min(trade_time) AS traded_at, min(recv_time) AS we_received_at
FROM binance.agg_trades
WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND px >= 606
  AND trade_time BETWEEN '2026-12-22 19:53:00' AND '2026-12-22 19:54:00'
UNION ALL
SELECT 'Binance spot', min(trade_time), min(recv_time)
FROM binance.agg_trades
WHERE market = 'spot' AND symbol = 'ZECUSDT' AND px >= 606
  AND trade_time BETWEEN '2026-12-22 19:53:00' AND '2026-12-22 19:54:00'
UNION ALL
SELECT 'Hyperliquid perp', min(f.block_time), min(b.begin_block_wall_time)
FROM hl.fills AS f
JOIN (SELECT block_number, begin_block_wall_time FROM hl.blocks
      WHERE block_time BETWEEN '2026-12-22 19:53:00' AND '2026-12-22 19:54:00') AS b USING block_number
WHERE f.coin = 'ZEC' AND f.px >= 606 AND f.block_time BETWEEN '2026-12-22 19:53:00' AND '2026-12-22 19:54:00'
UNION ALL
SELECT 'Hyperliquid spot', min(f.block_time), min(b.begin_block_wall_time)
FROM hl.fills AS f
JOIN (SELECT block_number, begin_block_wall_time FROM hl.blocks
      WHERE block_time BETWEEN '2026-12-22 19:53:00' AND '2026-12-22 19:54:00') AS b USING block_number
WHERE f.coin = '@272' AND f.px >= 606 AND f.block_time BETWEEN '2026-12-22 19:53:00' AND '2026-12-22 19:54:00'
)
ORDER BY traded_at
