import csv
import json
import os
import urllib.request
from pathlib import Path
from collections import defaultdict
from eth_utils import keccak

url = os.environ.get("ALCHEMY_RPC_URL")

if not url:
    for line in Path(".env").read_text().splitlines():
        if line.startswith(("export ALCHEMY_RPC_URL=", "ALCHEMY_RPC_URL=")):
            url = line.split("=", 1)[1].strip().strip("'\"")
            break

if not url:
    raise SystemExit("Alchemy RPC URL not found in .env")

def get_code(address):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_getCode",
        "params": [address, hex(25604938)]
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"].lower()

with open("results/verified_7702_switches.csv") as f:
    rows = list(csv.DictReader(f))

targets = sorted({
    r["observed_target"].lower()
    for r in rows
    if r["observed_target"].startswith("0x")
    and len(r["observed_target"]) == 42
})

reference = "0x89383882fc2d0cd4d7952a3267a3b6dae967e704"
reference_code = get_code(reference)

if reference_code == "0x":
    raise SystemExit("Reference contract has no code at this block.")

reference_hash = "0x" + keccak(
    bytes.fromhex(reference_code[2:])
).hex()

print("Original CrimeEnjoyor:", reference)
print("Reference hash:", reference_hash)
print("\n===== DELEGATE IMPLEMENTATIONS =====")

results = []
groups = defaultdict(list)

for address in targets:
    try:
        code = get_code(address)
        raw = bytes.fromhex(code[2:])
        fingerprint = "0x" + keccak(raw).hex()

        entry = {
            "address": address,
            "code_bytes": len(raw),
            "code_hash": fingerprint,
            "matches_crimeenjoyor_v1": (
                code != "0x" and fingerprint == reference_hash
            )
        }
        results.append(entry)
        groups[fingerprint].append(address)

        print(
            address,
            "| bytes:", len(raw),
            "| matches original:", entry["matches_crimeenjoyor_v1"]
        )
    except Exception as error:
        print(address, "| ERROR:", error)

print("\n===== IDENTICAL BYTECODE GROUPS =====")
for fingerprint, addresses in groups.items():
    if len(addresses) > 1:
        print("\nHash:", fingerprint)
        for address in addresses:
            print(" ", address)

output = Path("results/delegate_bytecode_fingerprints.csv")
if results:
    with output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

print("\nSaved:", output)
