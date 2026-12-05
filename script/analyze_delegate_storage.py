import csv
import json
import os
import subprocess
import urllib.request
from collections import defaultdict, Counter
from pathlib import Path

url = os.environ.get("ALCHEMY_RPC_URL")

if not url:
    for line in Path(".env").read_text().splitlines():
        if line.startswith(("export ALCHEMY_RPC_URL=", "ALCHEMY_RPC_URL=")):
            url = line.split("=", 1)[1].strip().strip("'\"")
            break

if not url:
    raise SystemExit("Alchemy URL missing from .env")

def rpc(method, params):
    req = urllib.request.Request(
        url,
        data=json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params
        }).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"]

print("===== 1. FUNCTION SELECTORS =====")

for signature in ["destination()", "initialize(address)"]:
    result = subprocess.run(
        ["cast", "sig", signature],
        capture_output=True, text=True
    )
    print(signature, "->", result.stdout.strip())

result = subprocess.run(
    ["cast", "4byte", "0x169f67ed"],
    capture_output=True, text=True, timeout=20
)
print("0x169f67ed:", result.stdout.strip() or "Unresolved")

print("\n===== 2. REAL ACCOUNT STORAGE AND GETTERS =====")

observations = [
    ("0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02", 25604750),
    ("0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02", 25604759),
    ("0xcce3dad4ced92322712933f4bdcaf4b0711c0e10", 25604750),
    ("0xcce3dad4ced92322712933f4bdcaf4b0711c0e10", 25604757),
]

probes = []

for account, block in observations:
    try:
        code = rpc("eth_getCode", [account, hex(block)])
        delegate = (
            "0x" + code[8:]
            if code.startswith("0xef0100") and len(code) == 48
            else "UNKNOWN"
        )

        slot = int(
            rpc("eth_getStorageAt", [account, "0x0", hex(block)]),
            16
        )

        low_address = "0x" + f"{slot & ((1 << 160) - 1):040x}"
        flag = (slot >> 160) & 0xff

        getter = rpc("eth_call", [
            {
                "to": account,
                "data": "0xb269681d"
            },
            hex(block)
        ])

        returned_address = (
            "0x" + getter[-40:]
            if len(getter) == 66 else "UNKNOWN"
        )

        match = returned_address.lower() == low_address.lower()

        record = {
            "account": account,
            "block": block,
            "delegate": delegate,
            "slot0_address": low_address,
            "slot0_flag": flag,
            "getter_address": returned_address,
            "getter_matches_slot0": match
        }
        probes.append(record)

        print("\nAccount:", account)
        print("Block:", block)
        print("Delegate:", delegate)
        print("Slot 0 address:", low_address)
        print("Byte 20:", flag)
        print("destination() result:", returned_address)
        print("Getter matches slot 0:", match)

    except Exception as error:
        print("\n", account, block, "ERROR:", error)

if probes:
    with open("results/delegate_getter_probes.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=probes[0].keys())
        writer.writeheader()
        writer.writerows(probes)

print("\n===== 3. STORAGE-ACCESS TRANSITION CLASSIFICATION =====")

with open("results/delegate_storage_opcodes.csv") as f:
    opcodes = {
        r["address"].lower(): r
        for r in csv.DictReader(f)
    }

with open("results/verified_7702_switches.csv") as f:
    snapshots = list(csv.DictReader(f))

accounts = defaultdict(list)

for row in snapshots:
    accounts[row["account"].lower()].append(row)

classifications = []

for account, history in accounts.items():
    history.sort(key=lambda x: int(x["block"]))

    events = [
        r for r in history
        if int(r["authorization_count"]) > 0
        and r["observed_target"].startswith("0x")
        and len(r["observed_target"]) == 42
    ]

    for before, after in zip(events, events[1:]):
        a = before["observed_target"].lower()
        b = after["observed_target"].lower()

        if a == b:
            continue

        a_info = opcodes.get(a)
        b_info = opcodes.get(b)

        if not a_info or not b_info:
            category = "UNKNOWN"
        else:
            a_storage = (
                int(a_info["SLOAD"]) + int(a_info["SSTORE"]) > 0
            )
            b_storage = (
                int(b_info["SLOAD"]) + int(b_info["SSTORE"]) > 0
            )

            if a_storage and b_storage:
                category = "BOTH_USE_STORAGE"
            elif a_storage or b_storage:
                category = "ONE_USES_STORAGE"
            else:
                category = "NEITHER_USES_STORAGE"

        classifications.append({
            "account": account,
            "from_block": before["block"],
            "to_block": after["block"],
            "from_delegate": a,
            "to_delegate": b,
            "category": category,
            "storage_nonempty_after": after["storage_nonempty"],
            "storage_unchanged": after["storage_unchanged"]
        })

counts = Counter(r["category"] for r in classifications)

print("Total transitions:", len(classifications))

for category in [
    "BOTH_USE_STORAGE",
    "ONE_USES_STORAGE",
    "NEITHER_USES_STORAGE",
    "UNKNOWN"
]:
    print(category + ":", counts[category])

print("\n===== BOTH IMPLEMENTATIONS ACCESS STORAGE =====")

for r in classifications:
    if r["category"] == "BOTH_USE_STORAGE":
        print("\nAccount:", r["account"])
        print("From:", r["from_delegate"])
        print("To:", r["to_delegate"])
        print("Storage unchanged:", r["storage_unchanged"])
        print("Storage nonempty:", r["storage_nonempty_after"])

if classifications:
    with open(
        "results/transition_storage_classification.csv",
        "w", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=classifications[0].keys()
        )
        writer.writeheader()
        writer.writerows(classifications)

print("\nEvidence files saved.")
