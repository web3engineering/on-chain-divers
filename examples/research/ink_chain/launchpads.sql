-- Every launchpad we index on Ink: when its first token appeared, how many tokens it has created,
-- and how many per day in the week of 16 to 22 December 2026. pad_xxxx = a launchpad contract we
-- index by address and have not matched to a product name yet.
SELECT venue AS launchpad,
    toString(toDate(min(block_timestamp))) AS first_launch,
    count() AS tokens_all_time,
    countIf(block_timestamp >= '2026-12-16 00:00:00' AND block_timestamp < '2026-12-23 00:00:00') AS tokens_last_week,
    round(tokens_last_week / 7) AS per_day_last_week,
    uniqExactIf(deployer, block_timestamp >= '2026-12-16 00:00:00' AND block_timestamp < '2026-12-23 00:00:00') AS creators_last_week
FROM ink.launchpad_creations FINAL
WHERE block_timestamp < '2026-12-23 00:00:00'
GROUP BY venue
ORDER BY tokens_last_week DESC, tokens_all_time DESC
