import csv
import json
import os
import urllib.request
from pathlib import Path
from collections import Counter, defaultdict
from eth_utils import keccak

url = os.environ.get("ALCHEMY_RPC_URL")

if not url:
    for line in Path(".env").read_text().splitlines():
        if line.startswith(("export ALCHEMY_RPC_URL=", "ALCHEMY_RPC_URL=")):
            url = line.split("=", 1)[1].strip().strip("'\"")
            break

if not url:
    raise SystemExit("Alchemy URL missing")

def rpc(method, params):
    request = urllib.request.Request(
        url,
        data=json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": params
        }).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as r:
        data = json.load(r)
    if "error" in data:
        raise RuntimeError(data["error"])
    return data["result"]

accounts = {
    "0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02",
    "0xcce3dad4ced92322712933f4bdcaf4b0711c0e10"
}

with open("results/mainnet_7702_pilot.csv") as f:
    auths = [
        r for r in csv.DictReader(f)
        if r["authorizing_eoa"].lower() in accounts
    ]

auths.sort(key=lambda r: (
    int(r["block_number"]),
    int(r["tx_index"]),
    int(r["auth_index"])
))

event_topic = "0x" + keccak(
    text="ForwardingSetup(address,address,bool)"
).hex()

print("===== 1. AUTHORIZATION TRANSACTION EVIDENCE =====")

evidence = []
cache = {}

for a in auths:
    tx_hash = a["tx_hash"]
    try:
        if tx_hash not in cache:
            cache[tx_hash] = (
                rpc("eth_getTransactionByHash", [tx_hash]),
                rpc("eth_getTransactionReceipt", [tx_hash])
            )
        tx, receipt = cache[tx_hash]

        if tx is None:
            print("Missing transaction:", tx_hash)
            continue

        record = {
            "account": a["authorizing_eoa"],
            "block": a["block_number"],
            "tx_hash": tx_hash,
            "authorization_nonce": a["authorization_nonce"],
            "delegate_target": a["delegate_target"],
            "tx_sender": tx.get("from"),
            "tx_recipient": tx.get("to"),
            "tx_method": (tx.get("input") or "0x")[:10],
            "tx_status": (
                int(receipt["status"], 16)
                if receipt and receipt.get("status") else None
            )
        }
        evidence.append(record)

        print("\nAccount:", record["account"])
        print("Block:", record["block"])
        print("Authorization target:", record["delegate_target"])
        print("Authorization nonce:", record["authorization_nonce"])
        print("Transaction:", tx_hash)
        print("Sender:", record["tx_sender"])
        print("Recipient:", record["tx_recipient"])
        print("Input selector:", record["tx_method"])
        print("Execution status:", record["tx_status"])

        matches = 0

        for log in (receipt or {}).get("logs", []):
            topics = log.get("topics", [])
            if not topics or topics[0].lower() != event_topic:
                continue

            raw = log.get("data", "0x")[2:]

            if len(raw) < 128:
                continue

            victim = (
                "0x" + topics[1][-40:]
                if len(topics) > 1 else "UNKNOWN"
            )
            destination = "0x" + raw[24:64]
            success = int(raw[64:128], 16) != 0

            if victim.lower() == record["account"].lower():
                matches += 1
                print(
                    "ForwardingSetup:",
                    "destination =", destination,
                    "| success =", success
                )

        print("Matching forwarding events:", matches)

    except Exception as e:
        print("ERROR:", tx_hash, str(e))

if evidence:
    path = Path("results/7702_case_transactions.csv")
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=evidence[0].keys()
        )
        writer.writeheader()
        writer.writerows(evidence)
    print("\nSaved:", path)

print("\n===== 2. FINAL TRANSITION CLASSIFICATION =====")

with open("results/transition_storage_classification.csv") as f:
    transitions = list(csv.DictReader(f))

categories = Counter(r["category"] for r in transitions)

for category, count in sorted(categories.items()):
    print(category, count)

print("\nStorage outcomes:")

outcomes = Counter()

for r in transitions:
    if r["storage_unchanged"] == "True":
        if r["storage_nonempty_after"] == "True":
            label = "UNCHANGED_NONEMPTY"
        else:
            label = "UNCHANGED_EMPTY"
    elif r["storage_unchanged"] == "False":
        label = "CHANGED"
    else:
        label = "UNKNOWN"

    outcomes[label] += 1

    if label != "UNCHANGED_NONEMPTY":
        print(
            "EXCEPTION:",
            r["account"],
            r["from_block"], "->", r["to_block"],
            label
        )

for label, count in sorted(outcomes.items()):
    print(label, count)

print("\nTotal verified transitions:", len(transitions))
