import argparse
import csv
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import rlp
from eth_keys import keys
from eth_utils import keccak

RPC_URL = "https://ethereum-rpc.publicnode.com"


def rpc(method, params):
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    }).encode()

    for attempt in range(4):
        try:
            request = urllib.request.Request(
                RPC_URL,
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.load(response)

            if "error" in data:
                raise RuntimeError(str(data["error"]))
            if data.get("result") is None:
                raise RuntimeError("RPC returned null")
            return data["result"]

        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def recover_signer(auth):
    message = b"\x05" + rlp.encode([
        int(auth["chainId"], 16),
        bytes.fromhex(auth["address"][2:]),
        int(auth["nonce"], 16),
    ])

    signature = keys.Signature(vrs=(
        int(auth["yParity"], 16),
        int(auth["r"], 16),
        int(auth["s"], 16),
    ))

    return signature.recover_public_key_from_msg_hash(
        keccak(message)
    ).to_checksum_address()


def write_csv(path, rows, columns):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


parser = argparse.ArgumentParser()
parser.add_argument("--start", type=int, default=25604639)
parser.add_argument("--blocks", type=int, default=30)
args = parser.parse_args()

if args.blocks < 1:
    parser.error("--blocks must be positive")

output = Path("results")
output.mkdir(exist_ok=True)

records = []
block_records = []

for number in range(args.start, args.start + args.blocks):
    try:
        block = rpc("eth_getBlockByNumber", [hex(number), True])
    except Exception as exc:
        print(f"Stopped at block {number}: {exc}")
        break

    timestamp = datetime.fromtimestamp(
        int(block["timestamp"], 16),
        timezone.utc,
    ).isoformat()

    transactions = block["transactions"]
    type4 = [
        tx for tx in transactions
        if int(tx["type"], 16) == 4
    ]

    count = 0

    for tx in type4:
        for index, auth in enumerate(
            tx.get("authorizationList", [])
        ):
            signer = recover_signer(auth)

            records.append({
                "block_number": number,
                "block_time_utc": timestamp,
                "tx_hash": tx["hash"],
                "tx_index": int(tx["transactionIndex"], 16),
                "tx_sender": tx["from"],
                "auth_index": index,
                "authorizing_eoa": signer,
                "delegate_target": auth["address"].lower(),
                "chain_id": int(auth["chainId"], 16),
                "authorization_nonce": int(auth["nonce"], 16),
                "is_clear": int(auth["address"], 16) == 0,
                "applied_status": "unknown",
            })
            count += 1

    block_records.append({
        "block_number": number,
        "block_time_utc": timestamp,
        "block_hash": block["hash"],
        "total_transactions": len(transactions),
        "type4_transactions": len(type4),
        "authorization_tuples": count,
    })

    if len(block_records) % 10 == 0:
        print(
            f"Scanned {len(block_records)} blocks; "
            f"collected {len(records)} authorizations"
        )

write_csv(
    output / "mainnet_7702_pilot.csv",
    records,
    [
        "block_number", "block_time_utc",
        "tx_hash", "tx_index", "tx_sender",
        "auth_index", "authorizing_eoa",
        "delegate_target", "chain_id",
        "authorization_nonce", "is_clear",
        "applied_status",
    ],
)

write_csv(
    output / "mainnet_7702_blocks_pilot.csv",
    block_records,
    [
        "block_number", "block_time_utc", "block_hash",
        "total_transactions", "type4_transactions",
        "authorization_tuples",
    ],
)

unique_accounts = {
    r["authorizing_eoa"].lower() for r in records
}
unique_targets = {
    r["delegate_target"] for r in records
}

print("\n===== PILOT RESULTS =====")
print("Blocks scanned:", len(block_records))
print("Total transactions:", sum(
    b["total_transactions"] for b in block_records
))
print("EIP-7702 transactions:", sum(
    b["type4_transactions"] for b in block_records
))
print("Authorization tuples:", len(records))
print("Unique recovered EOAs:", len(unique_accounts))
print("Distinct delegate targets:", len(unique_targets))
print("Clear-delegation tuples:", sum(
    r["is_clear"] for r in records
))
print("Saved: results/mainnet_7702_pilot.csv")
print("Saved: results/mainnet_7702_blocks_pilot.csv")
