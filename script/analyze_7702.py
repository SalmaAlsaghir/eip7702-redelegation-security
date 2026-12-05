import csv
from collections import Counter, defaultdict

PATH = "results/mainnet_7702_pilot.csv"

with open(PATH, newline="") as f:
    rows = list(csv.DictReader(f))

rows.sort(key=lambda r: (
    int(r["block_number"]),
    int(r["tx_index"]),
    int(r["auth_index"])
))

by_account = defaultdict(list)
targets = Counter()

for row in rows:
    account = row["authorizing_eoa"].lower()
    target = row["delegate_target"].lower()
    by_account[account].append(row)
    targets[target] += 1

repeated_accounts = {
    a: records for a, records in by_account.items()
    if len(records) > 1
}

changed_accounts = []
aba_candidates = []
same_nonce_candidates = []

for account, records in repeated_accounts.items():
    path = []

    for record in records:
        target = record["delegate_target"].lower()
        if not path or path[-1] != target:
            path.append(target)

    if len(path) >= 2:
        changed_accounts.append((account, path))

    if any(
        path[i] == path[i + 2]
        and path[i] != path[i + 1]
        for i in range(len(path) - 2)
    ):
        aba_candidates.append((account, path))

    nonces = [
        int(r["authorization_nonce"])
        for r in records
    ]
    if len(nonces) != len(set(nonces)):
        same_nonce_candidates.append(account)

print("===== REDELEGATION PILOT =====")
print("Authorization tuples:", len(rows))
print("Unique accounts:", len(by_account))
print("Accounts appearing multiple times:", len(repeated_accounts))
print("Accounts with distinct target changes:", len(changed_accounts))
print("Candidate A-B-A accounts:", len(aba_candidates))
print("Accounts with repeated authorization nonces:",
      len(same_nonce_candidates))

print("\n===== TOP 5 DELEGATION TARGETS =====")
for target, count in targets.most_common(5):
    print(count, target)

print("\n===== CANDIDATE TARGET CHANGES =====")
for account, path in changed_accounts[:10]:
    print(account)
    for target in path:
        print("  ->", target)

print("\n===== CANDIDATE A-B-A PATTERNS =====")
for account, path in aba_candidates[:10]:
    print(account, " -> ".join(path))

print("\nNote: These are observed authorization sequences,")
print("not confirmed applied EIP-7702 state transitions.")
