"""Launches bought before their create, per 1,000 launches, by validator and by the landing
service the creator tipped. 17 Dec to 24 Dec 2026 UTC.

A launch counts when some wallet has a buy of the token in a block before the create, or
earlier in the same block. The creator and wallets seen on fewer than three creators are
left out. Each cell is: of the launches this validator handled whose create tipped this
service, how many per thousand were bought before the create.

`heat("leader")` takes the validator that built the block with the create.
`heat("previous")` takes the validator that led the four slots just before that block.

The validator is the one that received the block reward (`solana_blocks.validator`); names
come from the on-chain validator info, saved on 24 Dec 2026. The twelve validators with the
most launches are shown, and all validators together in the top row. "Other tip services" is
every other service in our `landing_services` table: Helius, Jito, Astralane, Nozomi and the rest.
"""

import json

import ocd

NAMES = json.loads((ocd.ROOT / "examples/research/pre_create_buys/validator_names_2026-12-24.json").read_text())["names"]
SERVICES = ["Hello Moon", "other tip services", "no tip"]


def heat(role: str) -> list[dict]:
    slot = "l.cslot" if role == "leader" else "toUInt32(l.cslot - l.cslot % 4 - 1)"
    found = ocd.query(
        f"""
        WITH
            toDateTime('2026-12-17 00:00:00', 'UTC') AS t_from,
            toDateTime('2026-12-24 00:00:00', 'UTC') AS t_to,
            (SELECT groupArray(address) FROM landing_services WHERE service = 'Hello Moon') AS hello_moon,
            (SELECT groupArray(address) FROM landing_services) AS any_service,
            launches AS (
                SELECT mint, slot AS cslot, tx_idx AS cidx, creator,
                    arrayMap(t -> JSONExtractString(t, 'to'), JSONExtractArrayRaw(top_level_transfers_json)) AS paid_to,
                    multiIf(hasAny(paid_to, hello_moon), 'Hello Moon',
                            hasAny(paid_to, any_service), 'other tip services', 'no tip') AS service
                FROM pumpfun_token_creation
                WHERE block_time >= t_from AND block_time < t_to
            ),
            early AS (
                SELECT b.base_coin AS mint, b.signing_wallet AS wallet, any(l.creator) AS creator
                FROM pumpfun_v2_swaps AS b
                JOIN launches AS l ON l.mint = b.base_coin
                WHERE b.block_time >= t_from - INTERVAL 1 MINUTE AND b.block_time < t_to
                  AND b.direction = 'buy'
                  AND b.slot >= l.cslot - 50
                  AND (b.slot < l.cslot OR (b.slot = l.cslot AND b.tx_idx < l.cidx))
                  AND b.signing_wallet != l.creator
                GROUP BY mint, wallet
            ),
            regulars AS (SELECT wallet FROM early GROUP BY wallet HAVING uniqExact(creator) >= 3),
            hit AS (SELECT DISTINCT mint FROM early WHERE wallet IN (SELECT wallet FROM regulars)),
            blocks AS (
                SELECT slot, trim(BOTH '\\0' FROM toString(validator)) AS v
                FROM solana_blocks
                WHERE block_time >= t_from - INTERVAL 1 MINUTE AND block_time < t_to
            )
        SELECT k.v AS validator, l.service AS service, count() AS launches,
            countIf(l.mint IN (SELECT mint FROM hit)) AS bought_before_create
        FROM launches AS l
        LEFT JOIN blocks AS k ON k.slot = {slot}
        GROUP BY validator, service
        """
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
                "bought_before_create": sum(r["bought_before_create"] for r in cells),
                "per_1000": round(sum(r["bought_before_create"] for r in cells) / max(launches, 1) * 1000, 1),
                "row": -rank,
                "column": column,
            })
    return rows


if __name__ == "__main__":
    ocd.show(heat("leader"))
