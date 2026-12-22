-- The six largest makers on the Hyperliquid ZEC perp, 18:00-23:00 UTC, and how toxic the flow they
-- filled was. markout_10s / markout_60s: how far the mid moved in the maker's favour 10 or 60 seconds
-- after each maker fill, in bps, volume-weighted. Negative = the taker was right (toxic flow).
-- pnl_usd_k: trading profit marked at 23:00, including the change in value of the starting position.
WITH
mids AS (
    SELECT coin, block_time AS t, (toFloat64(bids[1].px) + toFloat64(asks[1].px)) / 2 AS mid
    FROM hl.l2_top20_verified
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 17:59:00' AND '2026-12-22 23:02:00'
),
makers AS (
    SELECT user
    FROM hl.fills
    WHERE coin = 'ZEC' AND NOT crossed AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
    GROUP BY user
    ORDER BY sum(toFloat64(px * sz)) DESC
    LIMIT 6
),
fills AS (
    SELECT coin, user, block_time AS t, block_number, tid, side, crossed, toFloat64(px) AS px, toFloat64(sz) AS sz,
        toFloat64(fee) AS fee, toFloat64(start_position) AS start_position,
        block_time >= '2026-12-22 19:53:03' AS after_ignition
    FROM hl.fills
    WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
      AND user IN (SELECT user FROM makers)
),
marked AS (
    SELECT f.*, if(f.side = 'B', 1, -1) * (m10.mid / f.px - 1) * 1e4 AS mo10,
        if(f.side = 'B', 1, -1) * (m60.mid / f.px - 1) * 1e4 AS mo60
    FROM fills AS f
    ASOF JOIN (SELECT coin, t - INTERVAL 10 SECOND AS t, mid FROM mids) AS m10 ON f.coin = m10.coin AND f.t <= m10.t
    ASOF JOIN (SELECT coin, t - INTERVAL 60 SECOND AS t, mid FROM mids) AS m60 ON f.coin = m60.coin AND f.t <= m60.t
),
prices AS (
    SELECT argMinIf(px, (block_number, tid), block_time >= '2026-12-22 18:00:00') AS p0,
        argMaxIf(px, (block_number, tid), block_time < '2026-12-22 23:00:00') AS p1
    FROM hl.fills WHERE coin = 'ZEC' AND block_time BETWEEN '2026-12-22 18:00:00' AND '2026-12-22 23:00:00'
)
SELECT user AS wallet,
    round(sumIf(px * sz, NOT crossed) / 1e6, 1) AS maker_usd_m,
    round(countIf(crossed) / count(), 2) AS taker_fill_share,
    round(argMin(start_position, (block_number, tid))) AS position_18h,
    round(min(start_position + if(side = 'B', 1, -1) * sz)) AS min_position,
    round(argMax(start_position + if(side = 'B', 1, -1) * sz, (block_number, tid))) AS position_23h,
    round((sum(if(side = 'B', -1, 1) * px * sz) - sum(fee)
        + position_23h * any(toFloat64((SELECT p1 FROM prices))) - position_18h * any(toFloat64((SELECT p0 FROM prices)))) / 1e3) AS pnl_usd_k,
    round(sumIf(mo10 * px * sz, NOT crossed AND NOT after_ignition) / sumIf(px * sz, NOT crossed AND NOT after_ignition), 1) AS markout_10s_before,
    round(sumIf(mo10 * px * sz, NOT crossed AND after_ignition) / sumIf(px * sz, NOT crossed AND after_ignition), 1) AS markout_10s_after,
    round(sumIf(mo60 * px * sz, NOT crossed AND NOT after_ignition) / sumIf(px * sz, NOT crossed AND NOT after_ignition), 1) AS markout_60s_before,
    round(sumIf(mo60 * px * sz, NOT crossed AND after_ignition) / sumIf(px * sz, NOT crossed AND after_ignition), 1) AS markout_60s_after
FROM marked
GROUP BY user
ORDER BY maker_usd_m DESC
