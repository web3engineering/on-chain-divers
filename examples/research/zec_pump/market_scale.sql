-- How big is this market? The Hyperliquid ZEC perp on the evening of the move, next to the same
-- five hours (18:00-23:00 UTC) one day earlier. A wallet is a taker if it took from the book at
-- least once and a maker if at least one of its resting orders was filled; many are both.
-- over_1m: wallets that traded $1 million or more. top10_*_pct: the share of the ten largest.
WITH per_wallet AS (
    SELECT toDate(block_time) AS day, user,
        sumIf(toFloat64(px * sz), crossed) AS taker_usd,
        sumIf(toFloat64(px * sz), NOT crossed) AS maker_usd
    FROM hl.fills
    WHERE coin = 'ZEC'
      AND (block_time >= '2026-12-21 18:00:00' AND block_time < '2026-12-21 23:00:00'
        OR block_time >= '2026-12-22 18:00:00' AND block_time < '2026-12-22 23:00:00')
    GROUP BY day, user
)
SELECT if(day = '2026-12-22', '22 Dec, the move', '21 Dec, a quiet evening') AS evening,
    count() AS wallets,
    countIf(taker_usd > 0) AS takers,
    countIf(maker_usd > 0) AS makers,
    round(sum(taker_usd) / 1e6) AS usd_m,
    countIf(taker_usd + maker_usd >= 1e6) AS over_1m,
    round(arraySum(arraySlice(arrayReverseSort(groupArray(taker_usd)), 1, 10)) / sum(taker_usd) * 100) AS top10_taker_pct,
    round(arraySum(arraySlice(arrayReverseSort(groupArray(maker_usd)), 1, 10)) / sum(maker_usd) * 100) AS top10_maker_pct
FROM per_wallet
GROUP BY day
ORDER BY day
