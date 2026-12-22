-- Did the books get thinner? Every second: quoted spread, and dollars resting within 0.1% (10 bps)
-- of the mid on each side, summed. Medians per period.
WITH
grid AS (
    SELECT toDateTime64('2026-12-22 18:00:00', 3, 'UTC') + toIntervalSecond(number) AS t, 1 AS k
    FROM numbers(5 * 3600)
),
hl_perp AS (
    SELECT 1 AS k, block_time AS t, bids, asks FROM hl.l2_top20_verified
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:59:00' AND '2026-12-22 23:00:00'
),
hl_spot AS (
    SELECT 1 AS k, block_time AS t, bids, asks FROM hl.l2_top20_verified
    WHERE coin = '@272' AND block_time BETWEEN '2026-12-22 17:59:00' AND '2026-12-22 23:00:00'
),
bn_perp AS (
    SELECT 1 AS k, recv_time AS t, bids, asks FROM binance.depth20
    WHERE market = 'usdm' AND symbol = 'ZECUSDT' AND recv_time BETWEEN '2026-12-22 17:59:00' AND '2026-12-22 23:00:00'
),
sampled AS (
    SELECT multiIf(g.t < '2026-12-22 19:53:03', 'a: 18:00-19:53 before',
                   g.t < '2026-12-22 20:03:03', 'b: 19:53-20:03 first 10 min',
                   g.t < '2026-12-22 21:00:00', 'c: 20:03-21:00',
                   g.t < '2026-12-22 22:00:00', 'd: 21:00-22:00', 'e: 22:00-23:00') AS period,
        hp.bids AS hpb, hp.asks AS hpa, hs.bids AS hsb, hs.asks AS hsa, bp.bids AS bpb, bp.asks AS bpa
    FROM grid AS g
    ASOF LEFT JOIN hl_perp AS hp ON g.k = hp.k AND g.t >= hp.t
    ASOF LEFT JOIN hl_spot AS hs ON g.k = hs.k AND g.t >= hs.t
    ASOF LEFT JOIN bn_perp AS bp ON g.k = bp.k AND g.t >= bp.t
)
SELECT period,
    round(median((toFloat64(hpa[1].px) / toFloat64(hpb[1].px) - 1) * 1e4), 1) AS hl_perp_spread_bps,
    round(median((toFloat64(hsa[1].px) / toFloat64(hsb[1].px) - 1) * 1e4), 1) AS hl_spot_spread_bps,
    round(median((toFloat64(bpa[1].px) / toFloat64(bpb[1].px) - 1) * 1e4), 1) AS binance_perp_spread_bps,
    round(median(
        arraySum(arrayMap(x -> if(toFloat64(x.1) >= toFloat64(hpb[1].px + hpa[1].px) / 2 * 0.999, toFloat64(x.1 * x.2), 0), hpb))
      + arraySum(arrayMap(x -> if(toFloat64(x.1) <= toFloat64(hpb[1].px + hpa[1].px) / 2 * 1.001, toFloat64(x.1 * x.2), 0), hpa))) / 1e3) AS hl_perp_depth_10bps_usd_k,
    round(median(
        arraySum(arrayMap(x -> if(toFloat64(x.1) >= toFloat64(hsb[1].px + hsa[1].px) / 2 * 0.999, toFloat64(x.1 * x.2), 0), hsb))
      + arraySum(arrayMap(x -> if(toFloat64(x.1) <= toFloat64(hsb[1].px + hsa[1].px) / 2 * 1.001, toFloat64(x.1 * x.2), 0), hsa))) / 1e3) AS hl_spot_depth_10bps_usd_k,
    round(median(
        arraySum(arrayMap(x -> if(toFloat64(x.1) >= toFloat64(bpb[1].px + bpa[1].px) / 2 * 0.999, toFloat64(x.1 * x.2), 0), bpb))
      + arraySum(arrayMap(x -> if(toFloat64(x.1) <= toFloat64(bpb[1].px + bpa[1].px) / 2 * 1.001, toFloat64(x.1 * x.2), 0), bpa))) / 1e3) AS binance_perp_depth_10bps_usd_k
FROM sampled
GROUP BY period
ORDER BY period
