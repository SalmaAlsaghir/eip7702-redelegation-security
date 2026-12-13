# classify the 12 pilot accounts: do they share one slot-0 destination (forwarder pattern)?
# read-only: only eth_getStorageAt, eth_getCode and eth_getBalance calls
import csv, json, os, urllib.request
from collections import defaultdict
from pathlib import Path

# load the rpc url from env or .env (same approach as the other scripts)
url = os.environ.get("ALCHEMY_RPC_URL")
if not url:
    for line in Path(".env").read_text().splitlines():
        if line.startswith(("export ALCHEMY_RPC_URL=", "ALCHEMY_RPC_URL=")):
            url = line.split("=", 1)[1].strip().strip("'\"")
            break
if not url:
    raise SystemExit("ALCHEMY_RPC_URL missing")

def rpc(method, params):
    req = urllib.request.Request(
        url,
        data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)
    if "error" in res:
        raise RuntimeError(res["error"])
    return res["result"]

# last observed state per account = highest to_block in the transition file
last = {}
with open("results/transition_storage_classification.csv") as f:
    for row in csv.DictReader(f):
        acct, blk = row["account"], int(row["to_block"])
        if acct not in last or blk > last[acct][0]:
            last[acct] = (blk, row["to_delegate"])

rows = []
for acct, (blk, expected) in sorted(last.items()):
    for tag in (hex(blk), "latest"):
        slot0 = rpc("eth_getStorageAt", [acct, "0x0", tag])
        code = rpc("eth_getCode", [acct, tag])
        bal = int(rpc("eth_getBalance", [acct, tag]), 16) / 1e18
        # delegation designator = 0xef0100 + 20-byte address
        delegate = "0x" + code[8:48] if code.startswith("0xef0100") and len(code) == 48 else "none"
        word = int(slot0, 16)
        dest = "0x%040x" % (word & ((1 << 160) - 1))   # low 20 bytes
        flag = word >> 160                              # anything above the address
        rows.append({
            "account": acct,
            "at": "block %d" % blk if tag != "latest" else "latest",
            "delegate": delegate,
            "slot0_dest": dest,
            "slot0_flag": flag,
            "balance_eth": round(bal, 6),
        })

for r in rows:
    print(r["account"][:10], r["at"].ljust(15), "del=" + r["delegate"][:10], "dest=" + r["slot0_dest"][:12], "flag=%s" % r["slot0_flag"], "bal=%s" % r["balance_eth"])

# group accounts by destination at their last observed block
groups = defaultdict(set)
for r in rows:
    if r["at"].startswith("block") and r["slot0_dest"] != "0x" + "0" * 40:
        groups[r["slot0_dest"]].add(r["account"])
print("\nDESTINATION GROUPS (at last observed block)")
for d, accts in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    print(d, "->", len(accts), "accounts")
print("accounts with empty slot 0:", len(last) - sum(len(v) for v in groups.values()))

with open("results/forwarder_classification.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print("wrote results/forwarder_classification.csv")
