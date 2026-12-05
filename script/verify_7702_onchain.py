import csv
import json
import os
import time
import urllib.request
import urllib.error
from collections import defaultdict
from pathlib import Path

# automatically load the private rpc url.
url = os.environ.get("ALCHEMY_RPC_URL")
if not url:
    for line in Path(".env").read_text().splitlines():
        if line.startswith("export ALCHEMY_RPC_URL="):
            url = line.split("=", 1)[1].strip().strip("'\"")
            break

if not url:
    raise SystemExit("ALCHEMY_RPC_URL missing from .env")

def rpc(method, params):
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params
    }).encode()

    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"}
    )

    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.load(response)
            if "error" in data:
                raise RuntimeError(str(data["error"]))
            return data["result"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise

def decode_code(code):
    code = code.lower()
    if code == "0x":
        return "EMPTY"
    if code.startswith("0xef0100") and len(code) == 48:
        return "0x" + code[8:]
    return "OTHER"

with open("results/mainnet_7702_pilot.csv", newline="") as f:
    authorizations = list(csv.DictReader(f))

authorizations.sort(key=lambda r: (
    int(r["block_number"]),
    int(r["tx_index"]),
    int(r["auth_index"])
))

by_account = defaultdict(list)
for row in authorizations:
    by_account[row["authorizing_eoa"].lower()].append(row)

zero = "0x" + "0" * 40
candidates = {
    account: events
    for account, events in by_account.items()
    if len({
        e["delegate_target"].lower()
        for e in events
        if e["delegate_target"].lower() != zero
    }) >= 2
}

print("A->B candidate accounts:", len(candidates))

records = []
confirmed_accounts = 0
empty_root = (
    "0x56e81f171bcc55a6ff8345e692c0f86e5b48e01b996cadc001622fb5e363b421"
)

for account, events in candidates.items():
    events_by_block = defaultdict(list)
    for event in events:
        events_by_block[int(event["block_number"])].append(event)

    event_blocks = sorted(events_by_block)
    blocks = [event_blocks[0] - 1] + event_blocks

    previous = None
    observed_targets = []

    print("\nAccount:", account)

    for block in blocks:
        try:
            code = rpc("eth_getCode", [account, hex(block)])
            proof = rpc("eth_getProof", [account, [], hex(block)])
        except Exception as error:
            print("  Block", block, "ERROR:", error)
            previous = None
            continue

        target = decode_code(code)
        storage = proof["storageHash"].lower()
        nonce = int(proof["nonce"], 16)
        auths = events_by_block.get(block, [])
        expected = [a["delegate_target"].lower() for a in auths]

        # eip-7702 uses the zero address to clear code.
        expected = [
            "EMPTY" if x == zero else x
            for x in expected
        ]

        record = {
            "account": account,
            "block": block,
            "nonce": nonce,
            "observed_target": target,
            "expected_targets": ";".join(expected),
            "authorization_count": len(auths),
            "code_changed": (
                "" if previous is None
                else target != previous["observed_target"]
            ),
            "storage_hash": storage,
            "storage_nonempty": storage != empty_root,
            "storage_unchanged": (
                "" if previous is None
                else storage == previous["storage_hash"]
            ),
            "single_auth_target_matches": (
                "" if len(expected) != 1
                else target == expected[0]
            )
        }
        records.append(record)

        if auths and target not in ("EMPTY", "OTHER"):
            observed_targets.append(target)

        if auths:
            print(
                "  Block", block,
                "| observed:", target,
                "| expected:", ",".join(expected),
                "| storage nonempty:", storage != empty_root,
                "| storage unchanged:", record["storage_unchanged"]
            )

        previous = record

    if len(set(observed_targets)) >= 2:
        confirmed_accounts += 1
        print("  RESULT: multiple distinct delegated code states observed")
    else:
        print("  RESULT: distinct A->B states not confirmed")

output = Path("results/verified_7702_switches.csv")

if records:
    with output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

print("\n===== SUMMARY =====")
print("Candidate accounts:", len(candidates))
print("Accounts with >=2 observed nonzero delegates:", confirmed_accounts)
print("Evidence saved:", output)
