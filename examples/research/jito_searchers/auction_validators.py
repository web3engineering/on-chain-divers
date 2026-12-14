"""Which validators run 40 ms auctions? Measured from shreds, compared with what they announce.

For every leader in a 3-hour window we take the gaps between the starts of consecutive
bursts in its slots. A validator runs auctions if it led at least 8 slots and at least
half of its gaps are 35-45 ms. The gossip column is the client each validator announced
in gossip on 13 Dec 2026 (absent = not in gossip). The list used in the rest of the article was measured the same
way over the full 24 hours (auction_validators_2026-12-13.json).
"""

import ocd

T_FROM, T_TO = "toDateTime('2026-12-13 08:00:00', 'UTC')", "toDateTime('2026-12-13 11:00:00', 'UTC')"
GOSSIP = "examples/research/jito_searchers/leader_clients_2026-12-13.json"

rhythm = ocd.validator_rhythm(T_FROM, T_TO)
gossip = {v: group for group, vs in ocd.leader_clients(GOSSIP).items() for v in vs}
label = {"BAM": "BAM", "Jito": "Jito"}

out: dict[str, dict] = {}
for validator, r in rhythm.items():
    if r["slots"] < 8:
        continue
    g = label.get(gossip.get(validator), "other" if validator in gossip else "absent")
    o = out.setdefault(g, {"gossip_says": g, "validators": 0, "run_auctions": 0, "slots": 0, "slots_of_auction_validators": 0})
    auctions = r["on_grid"] * 2 >= r["gaps"]
    o["validators"] += 1
    o["run_auctions"] += auctions
    o["slots"] += r["slots"]
    o["slots_of_auction_validators"] += r["slots"] if auctions else 0
ocd.show(sorted(out.values(), key=lambda o: -o["slots"]))
