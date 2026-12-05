"""read-only checks of ordinary entry storage slots in four switching accounts."""

import csv
import json
import os
import urllib.request
from collections import defaultdict
from pathlib import Path

INPUT = Path("results/verified_7702_switches.csv")
OUTPUT = Path("results/entry_slot_audit.csv")
SLOTS = (0, 1, 2, 3)
ACCOUNTS = (
    "0x7869d53853a14235e48684b82e1858ae98bdbc3c",
    "0x95015e8fd43e23d87a536cbfa42ddbac3a0293a4",
    "0xd667f4af893a6030c4c731abf361f5c5920b3903",
    "0x2b330790f2073f70cacadb2b1a025977ee98f856",
)

URL = os.environ.get("ALCHEMY_RPC_URL")
if not URL:
    raise SystemExit("Set ALCHEMY_RPC_URL (for example, source .env) first.")


def rpc(method, params):
    request = urllib.request.Request(
        URL,
        data=json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": method, "params": params
        }).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = json.load(response)
    if "error" in payload:
        raise RuntimeError(f"{method} failed: {payload['error']}")
    if payload.get("result") is None:
        raise RuntimeError(f"{method} returned no result")
    return payload["result"]


def delegated_target(code):
    code = code.lower()
    if code.startswith("0xef0100") and len(code) == 48:
        return "0x" + code[8:]
    return "EMPTY" if code == "0x" else "OTHER"


with INPUT.open(newline="") as file:
    observations = list(csv.DictReader(file))

history = defaultdict(list)
for row in observations:
    if row["account"].lower() in ACCOUNTS:
        history[row["account"].lower()].append(row)

rows = []
for account in ACCOUNTS:
    if not history[account]:
        raise SystemExit(f"No verified snapshot rows for {account}")

    for snapshot in sorted(history[account], key=lambda r: int(r["block"])):
        block = int(snapshot["block"])
        block_tag = hex(block)
        code = rpc("eth_getCode", [account, block_tag])
        proof = rpc("eth_getProof", [account, [hex(s) for s in SLOTS], block_tag])
        values = {
            int(item["key"], 16): int(item["value"], 16)
            for item in proof["storageProof"]
        }
        current_target = delegated_target(code)
        record = {
            "account": account,
            "block": block,
            "snapshot_target": snapshot["observed_target"],
            "rpc_target": current_target,
            "code_matches_snapshot": current_target == snapshot["observed_target"].lower(),
            "storage_hash": proof["storageHash"].lower(),
            "storage_hash_matches_snapshot": (
                proof["storageHash"].lower() == snapshot["storage_hash"].lower()
            ),
        }
        for slot in SLOTS:
            record[f"slot_{slot}"] = f"0x{values[slot]:064x}"
        rows.append(record)
        nonzero = [slot for slot in SLOTS if values[slot] != 0]
        print(f"{account[:8]}... block {block} delegate={current_target} nonzero slots={nonzero}")

OUTPUT.parent.mkdir(exist_ok=True)
with OUTPUT.open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

if not all(r["code_matches_snapshot"] and r["storage_hash_matches_snapshot"] for r in rows):
    print("WARNING: Some RPC results differ from the saved historical snapshots.")

print(f"Saved {len(rows)} observations to {OUTPUT}")
print("Limit: slots 0-3 only; this cannot rule out hashed-slot or layout collisions.")
