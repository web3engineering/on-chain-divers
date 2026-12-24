"""What stakers earn on three validators, against the rest of the network. Snapshot of 24 Dec 2026.

Stake, commission, Jito MEV commission and the APY estimates come from the public Stakewiz API
(api.stakewiz.com/validators), saved in staking_yield_2026-12-24.json. `staking_apy` is inflation
and block rewards after commission, `mev_apy` is the stakers' share of Jito tips, `total_apy` is
the sum. `stake_earning_less_pct` is the share of all stake that sits on validators with a lower
total APY: 50 would be exactly the middle of the network.
"""

import json

import ocd

SNAPSHOT = json.loads((ocd.ROOT / "examples/research/pre_create_buys/staking_yield_2026-12-24.json").read_text())
WHO = {
    "AgasPtDaFpC1b9Zuj2xG5CzppnnySEE6F59Yk9KszXzZ": "Figment",
    "E8fRwe9kbkZLYVMq218BAD5fuTqQQe2ukr97cDSwbNTE": "Ledger by Figment",
    "HM19KBHDJy93DYEJv4iFayMmCbJ1QVAk2EDG6XDgmnJS": "Hello Moon",
}

validators = SNAPSHOT["validators"]
total_stake = sum(v["stake_sol"] for v in validators)


def weighted(key: str) -> float:
    return round(sum(v[key] * v["stake_sol"] for v in validators) / total_stake, 2)


rows = []
for v in validators:
    if v["identity"] in WHO:
        below = sum(o["stake_sol"] for o in validators if o["total_apy"] < v["total_apy"])
        rows.append({"validator": WHO[v["identity"]], "stake_sol": v["stake_sol"],
                     "commission_pct": v["commission_pct"], "mev_commission_pct": v["mev_commission_pct"],
                     "staking_apy": v["staking_apy"], "mev_apy": v["mev_apy"], "total_apy": v["total_apy"],
                     "stake_earning_less_pct": round(below / total_stake * 100)})
rows.sort(key=lambda r: -r["stake_sol"])
rows.append({"validator": f"All {len(validators)} validators, by stake", "stake_sol": total_stake,
             "commission_pct": weighted("commission_pct"), "mev_commission_pct": weighted("mev_commission_pct"),
             "staking_apy": weighted("staking_apy"), "mev_apy": weighted("mev_apy"), "total_apy": weighted("total_apy"),
             "stake_earning_less_pct": 50})
ocd.show(rows)
