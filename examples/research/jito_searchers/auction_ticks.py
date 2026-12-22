"""The auction ticks in slot 481107434, next to the bursts our Frankfurt shred receiver saw.

A BAM leader puts a small transaction into its block, signed by BAMgx3…o8LG and calling
program tickUcs…Y6N. Its 25 bytes of data are: a tag (1), the slot (u64), a timestamp in
nanoseconds (u64) and the auction length in nanoseconds (u64, 40 ms). The block is read
from the public RPC; the bursts are numbered as in slot_auctions.sql (a new one after a
10 ms gap). All times are ms since the first transaction of the slot reached us. The tick
time is the leader's clock, the arrival time ours.
"""

import ocd

SLOT = 481107434
TICK_PROGRAM = "tickUcsEQegChaAuo9VYQQztB4ZGApY6ZT4FkULWY6N"

block = ocd.rpc("getBlock", [SLOT, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1,
                                    "transactionDetails": "full", "rewards": False}], url=ocd.ARCHIVE_RPC_URL)
ticks = {}
for tx_idx, tx in enumerate(block["transactions"]):
    for ix in tx["transaction"]["message"]["instructions"]:
        if ix["programId"] == TICK_PROGRAM:
            data = ocd.b58decode(ix["data"])
            ticks[tx_idx] = {
                "slot": int.from_bytes(data[1:9], "little"),
                "stamp_ns": int.from_bytes(data[9:17], "little"),
                "auction_ms": int.from_bytes(data[17:25], "little") / 1e6,
            }

bursts = ocd.query(f"""
    WITH arrivals AS (
        SELECT tx_idx, toUnixTimestamp64Nano(ts) AS ns, ns - min(ns) OVER () AS since_first_ns
        FROM indexer3_tx_timestamps_shreds_reflow_fra
        WHERE slot = {SLOT}
    ),
    gaps AS (
        SELECT tx_idx, ns, since_first_ns,
            if(since_first_ns - lagInFrame(since_first_ns, 1, since_first_ns)
                OVER (ORDER BY tx_idx ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) >= 10e6, 1, 0) AS new_burst
        FROM arrivals
    )
    SELECT tx_idx, ns - since_first_ns AS first_ns, since_first_ns,
        1 + sum(new_burst) OVER (ORDER BY tx_idx ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS burst
    FROM gaps
    ORDER BY tx_idx
""")
first_ns = bursts[0]["first_ns"]
burst_of = {b["tx_idx"]: b["burst"] for b in bursts}
members: dict[int, list] = {}
for b in bursts:
    members.setdefault(b["burst"], []).append(b)

rows = []
for tx_idx, t in sorted(ticks.items()):
    burst = members[burst_of[tx_idx]]
    rows.append({
        "tick_tx_idx": tx_idx,
        "slot_in_data": t["slot"],
        "auction_ms": t["auction_ms"],
        "tick_stamp_ms": round((t["stamp_ns"] - first_ns) / 1e6, 1),
        "in_burst": burst_of[tx_idx],
        "burst_arrived_ms": round(burst[0]["since_first_ns"] / 1e6, 1),
        "burst_tx_idx": f"{burst[0]['tx_idx']}-{burst[-1]['tx_idx']}",
    })
ocd.show(rows)
