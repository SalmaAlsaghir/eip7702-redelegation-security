import csv
import json
import os
import urllib.request
from pathlib import Path
from collections import Counter

url = os.environ.get("ALCHEMY_RPC_URL")

if not url:
    for line in Path(".env").read_text().splitlines():
        if line.startswith(("export ALCHEMY_RPC_URL=", "ALCHEMY_RPC_URL=")):
            url = line.split("=", 1)[1].strip().strip("'\"")
            break

if not url:
    raise SystemExit("Alchemy RPC URL not found.")

BLOCK = 25604938

def get_code(address):
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_getCode",
        "params": [address, hex(BLOCK)]
    }).encode()

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)

    if "error" in result:
        raise RuntimeError(result["error"])

    return bytes.fromhex(result["result"][2:])

def strip_metadata(code):
    # solidity commonly appends cbor metadata followed by
    # a two-byte big-endian metadata length.
    if len(code) < 4:
        return code, 0

    length = int.from_bytes(code[-2:], "big")
    start = len(code) - length - 2

    if length > 0 and start >= 0:
        # cbor map major type = 5
        if code[start] >> 5 == 5:
            return code[:start], length + 2

    return code, 0

OPCODES = {
    0x54: "SLOAD",
    0x55: "SSTORE",
    0xF4: "DELEGATECALL",
    0xF2: "CALLCODE"
}

def scan(code):
    counts = Counter()
    i = 0

    while i < len(code):
        op = code[i]

        if op in OPCODES:
            counts[OPCODES[op]] += 1

        # push1-push32: skip immediate bytes.
        if 0x60 <= op <= 0x7F:
            i += 1 + (op - 0x5F)
        else:
            i += 1

    return counts

with open("results/delegate_bytecode_fingerprints.csv") as f:
    addresses = sorted({
        row["address"].lower()
        for row in csv.DictReader(f)
    })

rows = []

print("===== DELEGATE STORAGE OPCODE SCAN =====")

for address in addresses:
    try:
        original = get_code(address)
        executable, metadata_bytes = strip_metadata(original)
        counts = scan(executable)

        row = {
            "address": address,
            "runtime_bytes": len(original),
            "metadata_bytes_removed": metadata_bytes,
            "SLOAD": counts["SLOAD"],
            "SSTORE": counts["SSTORE"],
            "DELEGATECALL": counts["DELEGATECALL"],
            "CALLCODE": counts["CALLCODE"]
        }

        rows.append(row)

        print(
            address,
            "| SLOAD:", row["SLOAD"],
            "| SSTORE:", row["SSTORE"],
            "| DELEGATECALL:", row["DELEGATECALL"],
            "| CALLCODE:", row["CALLCODE"]
        )

    except Exception as error:
        print(address, "ERROR:", error)

if rows:
    path = Path("results/delegate_storage_opcodes.csv")

    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("\nSaved:", path)
    print(
        "Contracts with direct storage opcodes:",
        sum(r["SLOAD"] > 0 or r["SSTORE"] > 0 for r in rows)
    )
    print(
        "Contracts with indirect execution opcodes:",
        sum(r["DELEGATECALL"] > 0 or r["CALLCODE"] > 0 for r in rows)
    )
