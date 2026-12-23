-- Ink day by day, 7 to 22 December 2026: DEX swaps, their USD volume, the wallets that sent them,
-- and the tokens created on launchpads.
WITH
    -- USD₮0, USDC, USDG, USDC.e count as $1. WETH and native ETH get the hourly median price of
    -- their swaps against those stablecoins. A swap with neither on one side has no USD value.
    ['0x0200c29006150606b650577bbe7b6248f58470c1', '0x2d270e6886d130d724215a266106e6832161eaed',
     '0xe343167631d89b6ffc58b88d6b7fb0228795491d', '0xf1815bd50389c46847f0bda824ec8da914045d14'] AS stables,
    ['0x4200000000000000000000000000000000000006', '0x0000000000000000000000000000000000000000'] AS eth,
recent AS (
    SELECT * FROM ink.swaps FINAL
    WHERE block_timestamp >= '2026-12-07 00:00:00' AND block_timestamp < '2026-12-23 00:00:00'
),
eth_price AS (
    SELECT toStartOfHour(block_timestamp) AS hour,
        median(if(has(eth, token_in), amount_out / amount_in, amount_in / amount_out) * 1e12) AS eth_usd
    FROM recent
    WHERE (has(eth, token_in) AND has(stables, token_out) AND amount_out > 100e6)
       OR (has(eth, token_out) AND has(stables, token_in) AND amount_in > 100e6)
    GROUP BY hour
),
priced AS (
    SELECT s.*, multiIf(
        has(stables, token_in), amount_in / 1e6,
        has(stables, token_out), amount_out / 1e6,
        has(eth, token_in), amount_in / 1e18 * eth_usd,
        has(eth, token_out), amount_out / 1e18 * eth_usd,
        NULL) AS usd
    FROM recent AS s
    LEFT JOIN eth_price AS p ON p.hour = toStartOfHour(s.block_timestamp)
)
SELECT formatDateTime(d.day, '%d %b') AS day, d.swaps AS swaps, d.volume_usd_m AS volume_usd_m, d.wallets AS wallets,
    l.launches AS launches
FROM (
    SELECT toDate(block_timestamp) AS day, count() AS swaps, round(sum(usd) / 1e6, 1) AS volume_usd_m,
        uniqExact(transaction_from) AS wallets
    FROM priced GROUP BY day
) AS d
LEFT JOIN (
    SELECT toDate(block_timestamp) AS day, count() AS launches
    FROM ink.launchpad_creations FINAL GROUP BY day
) AS l ON l.day = d.day
ORDER BY d.day
