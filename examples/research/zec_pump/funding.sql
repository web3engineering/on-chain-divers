-- Hourly funding of the ZEC perp on Hyperliquid. A positive rate means longs pay shorts.
-- The payment at hour H is computed from the perp's premium during the hour before it.
SELECT formatDateTime(toStartOfHour(block_time), '%H:%i') AS paid_at_utc,
    round(any(toFloat64(funding_rate)) * 1e4, 3) AS rate_bps_per_hour,
    round(-sumIf(toFloat64(funding_amount), szi > 0) / 1e3, 1) AS paid_by_longs_usd_k,
    round(sumIf(toFloat64(szi), szi > 0)) AS open_long_zec
FROM hl.funding_deltas
WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:30:00' AND '2026-12-22 23:30:00'
GROUP BY paid_at_utc
ORDER BY paid_at_utc
