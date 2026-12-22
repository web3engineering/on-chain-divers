-- Wallets that bought the most ZEC (net) on the Hyperliquid perp in the two hours before the ignition,
-- how they bought, and how they got out. taker_share: share of the bought ZEC taken from the book
-- with market or crossing orders; the rest rested as limit orders and was filled by others.
-- position_before_zec: the position before the wallet's first trade in the window (negative = short).
-- sell_taker_share: the same for what they sold after the ignition.
WITH
before AS (
    SELECT user,
        argMin(toFloat64(start_position), (block_number, tid)) AS position_before_zec,
        sum(if(side = 'B', 1, -1) * toFloat64(sz)) AS net_bought_zec,
        sumIf(toFloat64(px * sz), side = 'B') / sumIf(toFloat64(sz), side = 'B') AS avg_buy_px,
        sumIf(toFloat64(sz), side = 'B' AND crossed) / sumIf(toFloat64(sz), side = 'B') AS taker_share,
        uniqExactIf(oid, side = 'B') AS buy_orders,
        minIf(block_time, side = 'B') AS first_buy
    FROM hl.fills
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:53:03' AND '2026-12-22 19:53:03'
    GROUP BY user
    HAVING net_bought_zec >= 200
),
after AS (
    SELECT user,
        sumIf(toFloat64(px * sz), side = 'A' AND after) / nullIf(sumIf(toFloat64(sz), side = 'A' AND after), 0) AS avg_sell_px,
        sumIf(toFloat64(sz), side = 'A' AND after) AS sold_zec,
        sumIf(toFloat64(sz), side = 'A' AND after AND crossed) / nullIf(sold_zec, 0) AS sell_taker_share,
        if(sold_zec > 0, formatDateTime(quantileIf(0.5)(block_time, side = 'A' AND after), '%H:%i'), NULL) AS median_sell_utc,
        argMax(toFloat64(start_position) + if(side = 'B', 1, -1) * toFloat64(sz), (block_number, tid)) AS position_23h
    FROM (SELECT *, block_time > '2026-12-22 19:53:03' AS after FROM hl.fills
          WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:53:03' AND '2026-12-22 23:00:00')
    WHERE user IN (SELECT user FROM before)
    GROUP BY user
)
SELECT b.user AS wallet, formatDateTime(b.first_buy, '%H:%i:%S') AS first_buy_utc, round(b.position_before_zec) AS position_before_zec, round(b.net_bought_zec) AS net_bought_zec,
    round(b.avg_buy_px, 2) AS avg_buy_px, b.buy_orders, round(b.taker_share, 2) AS taker_share,
    round(a.sold_zec) AS sold_after_zec, round(a.avg_sell_px, 2) AS avg_sell_px, round(a.sell_taker_share, 2) AS sell_taker_share,
    a.median_sell_utc, round(a.position_23h) AS position_23h_zec
FROM before AS b
JOIN after AS a USING user
ORDER BY net_bought_zec DESC
