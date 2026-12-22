-- The first three seconds, every 100 ms: best bid and ask on four books.
-- Hyperliquid books are taken at block time, Binance books at the time our capture received them.
-- buy_hl_perp_edge_bps: buy Hyperliquid perp at its ask, the Binance perp bid is this much higher.
WITH
grid AS (
    SELECT toDateTime64('2026-12-22 19:53:03.0', 3, 'UTC') + toIntervalMillisecond(100 * number) AS t, 1 AS k
    FROM numbers(31)
),
hl_perp AS (
    SELECT 1 AS k, block_time AS t, toFloat64(bids[1].px) AS bid, toFloat64(asks[1].px) AS ask
    FROM hl.l2_top20_verified
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 19:52:30' AND '2026-12-22 19:53:07'
),
hl_spot AS (
    SELECT 1 AS k, block_time AS t, toFloat64(bids[1].px) AS bid, toFloat64(asks[1].px) AS ask
    FROM hl.l2_top20_verified
    WHERE coin = '@272' AND block_time BETWEEN '2026-12-22 19:52:30' AND '2026-12-22 19:53:07'
),
bn_perp AS (
    SELECT 1 AS k, recv_time AS t, toFloat64(bid_px) AS bid, toFloat64(ask_px) AS ask
    FROM binance.book_ticker
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 19:52:30' AND '2026-12-22 19:53:07'
),
bn_spot AS (
    SELECT 1 AS k, recv_time AS t, toFloat64(bid_px) AS bid, toFloat64(ask_px) AS ask
    FROM binance.book_ticker
    WHERE market = 'spot' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 19:52:30' AND '2026-12-22 19:53:07'
)
SELECT substring(toString(g.t), 12, 10) AS t_utc,
    bn_perp.bid AS binance_perp_bid, bn_spot.bid AS binance_spot_bid,
    hl_perp.ask AS hl_perp_ask, hl_spot.ask AS hl_spot_ask,
    round((bn_perp.bid / hl_perp.ask - 1) * 1e4, 1) AS buy_hl_perp_edge_bps
FROM grid AS g
ASOF LEFT JOIN bn_perp ON g.k = bn_perp.k AND g.t >= bn_perp.t
ASOF LEFT JOIN bn_spot ON g.k = bn_spot.k AND g.t >= bn_spot.t
ASOF LEFT JOIN hl_perp ON g.k = hl_perp.k AND g.t >= hl_perp.t
ASOF LEFT JOIN hl_spot ON g.k = hl_spot.k AND g.t >= hl_spot.t
ORDER BY g.t
