"""Launches where one wallet has a buy right AFTER the create, too close to be a reaction,
per 1,000 launches, by validator and by the landing service the creator tipped.
17 Dec to 24 Dec 2026 UTC.

"Too close" = a buy attempt in the create's slot, later in the block than the create, that
reached our Frankfurt shred receiver no later than 2 ms after it. The rows are the validator
that built the block (reward recipient in `solana_blocks`, named from the on-chain validator
info of 24 Dec 2026): the twelve with the most launches and all validators together.
"Other tip services" is every other service in our `landing_services` table: Helius, Jito,
Astralane, Nozomi and the rest.
"""

import json

import ocd

NAMES = json.loads((ocd.ROOT / "examples/research/pre_create_buys/validator_names_2026-12-24.json").read_text())["names"]
SERVICES = ["Hello Moon", "other tip services", "no tip"]


def heat(wallet: str) -> list[dict]:
    found = ocd.query(
        """
        WITH
            toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
            toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
            (SELECT groupArray(address) FROM landing_services WHERE service = 'Hello Moon') AS hello_moon,
            (SELECT groupArray(address) FROM landing_services) AS any_service,
            launches AS (
                SELECT mint, slot AS cslot, tx_idx AS cidx,
                    arrayMap(t -> JSONExtractString(t, 'to'), JSONExtractArrayRaw(top_level_transfers_json)) AS paid_to,
                    multiIf(hasAny(paid_to, hello_moon), 'Hello Moon',
                            hasAny(paid_to, any_service), 'other tip services', 'no tip') AS service
                FROM pumpfun_token_creation
                WHERE block_time >= t_from AND block_time < t_to
            ),
            attempts AS (
                SELECT b.base_coin AS mint, b.slot AS slot, b.tx_idx AS tx_idx, any(l.cidx) AS cidx
                FROM pumpfun_v2_swaps AS b
                JOIN launches AS l ON l.mint = b.base_coin
                WHERE b.block_time >= t_from AND b.block_time < t_to
                  AND b.signing_wallet = {wallet:String}
                  AND b.direction = 'buy' AND b.slot = l.cslot AND b.tx_idx > l.cidx
                GROUP BY mint, slot, tx_idx
            ),
            seen AS (
                SELECT toUInt32(slot) AS slot, toUInt16(tx_idx) AS tx_idx, min(ts) AS seen_at
                FROM indexer3_tx_timestamps_shreds_reflow_fra
                WHERE ts >= t_from - INTERVAL 1 MINUTE AND ts < t_to + INTERVAL 1 MINUTE
                  AND (slot, tx_idx) GLOBAL IN (
                      SELECT toUInt64(slot), toUInt32(tx_idx) FROM attempts
                      UNION DISTINCT
                      SELECT toUInt64(slot), toUInt32(cidx) FROM attempts)
                GROUP BY slot, tx_idx
            ),
            close AS (
                SELECT DISTINCT a.mint AS mint
                FROM attempts AS a
                JOIN seen AS s ON s.slot = a.slot AND s.tx_idx = a.tx_idx
                JOIN seen AS c ON c.slot = a.slot AND c.tx_idx = a.cidx
                WHERE dateDiff('microsecond', c.seen_at, s.seen_at) <= 2000
            ),
            blocks AS (
                SELECT slot, trim(BOTH '\\0' FROM toString(validator)) AS v
                FROM solana_blocks
                WHERE block_time >= t_from - INTERVAL 1 MINUTE AND block_time < t_to
            )
        SELECT k.v AS validator, l.service AS service, count() AS launches,
            countIf(l.mint IN (SELECT mint FROM close)) AS bought_at_create
        FROM launches AS l
        LEFT JOIN blocks AS k ON k.slot = l.cslot
        GROUP BY validator, service
        """,
        {"wallet": wallet},
    )
    size: dict[str, int] = {}
    for r in found:
        size[r["validator"]] = size.get(r["validator"], 0) + r["launches"]
    biggest = sorted((v for v in size if v), key=size.get, reverse=True)[:12]
    rows = []
    for rank, validator in enumerate(["all"] + biggest):
        for column, service in enumerate(SERVICES):
            cells = [r for r in found if r["service"] == service and validator in ("all", r["validator"])]
            launches = sum(r["launches"] for r in cells)
            rows.append({
                "validator": "All validators" if validator == "all" else NAMES.get(validator, ocd.short(validator)),
                "creator_tipped": service,
                "launches": launches,
                "bought_at_create": sum(r["bought_at_create"] for r in cells),
                "per_1000": round(sum(r["bought_at_create"] for r in cells) / max(launches, 1) * 1000, 1),
                "row": -rank,
                "column": column,
            })
    return rows


if __name__ == "__main__":
    ocd.show(heat("6Z91Dgiz9E44bMW11rQuMBjt1NwwPoQGXFNZieGfVtAb"))
