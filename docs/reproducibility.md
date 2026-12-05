# Reproducing the EIP-7702 project

Run commands from the repository root. The checked-in `results/` files are a
fixed research snapshot; there is no need to rerun every RPC query to review
or test the project.

## Environment and local tests

Requirements: Python 3, Foundry (`forge` and `cast`), and an Ethereum mainnet
RPC endpoint with **historical state** access for the fork and storage queries.
The repository uses `lib/forge-std` as a Git submodule.

```bash
git submodule update --init --recursive
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `ALCHEMY_RPC_URL` in your local `.env` to an archive-capable mainnet RPC URL.
Never commit `.env` or print the URL to issue reports. The name of the variable
is historical; the endpoint does not have to be Alchemy if it supports the
required RPC methods.

```bash
source .env
forge test --summary
```

The expected result as of the current project revision is **22 passing tests**
across `RedelegationTest` (9), `ImprovementsTest` (5),
`MainnetInformedMigrationTest` (3), and `ERC7779StudyTest` (5). The fork tests
use block `25604759` and require `eth_getCode`/historical storage access.
The other suites are local. These are assertions about the defined test
scenarios, not verification of all possible wallet behaviors.

## Data provenance and collection

The sample covers Ethereum mainnet blocks **25,604,639–25,604,938** (300
consecutive blocks on July 24, 2026). The initial collection uses the public
RPC URL hardcoded in `script/collect_7702.py`. The remaining historical-state
scripts use `ALCHEMY_RPC_URL`; some need `eth_getProof` and `eth_call` as well
as transaction/receipt lookups.

### Pipeline and outputs

| Order | Command | Input | Primary output |
|---|---|---|---|
| 1 | `python script/collect_7702.py --start 25604639 --blocks 300` | Full blocks + EIP-7702 transaction authorization lists from public JSON-RPC | `results/mainnet_7702_pilot.csv`, `results/mainnet_7702_blocks_pilot.csv` |
| 2 | `python script/analyze_7702.py` | Authorization CSV | Console summary of candidate redelegations; does not write a file |
| 3 | `python script/verify_7702_onchain.py` | Authorization CSV; archive `eth_getCode` and `eth_getProof` | `results/verified_7702_switches.csv` |
| 4 | `python script/fingerprint_delegates.py` | Verified switches; archived implementation bytecode | `results/delegate_bytecode_fingerprints.csv` |
| 5 | `python script/scan_storage_opcodes.py` | Fingerprints; implementation bytecode | `results/delegate_storage_opcodes.csv` |
| 6 | `python script/analyze_delegate_storage.py` | Verified switches and opcode scan; historical storage and getter RPC calls | `results/delegate_getter_probes.csv`, `results/transition_storage_classification.csv` |
| 7 | `python script/finalize_7702_pilot.py` | Collection CSV and classified transitions; transaction/receipt RPC calls | `results/7702_case_transactions.csv` and printed event analysis |
| Optional | `python script/audit_entry_slots.py` | Verified switches; historical code and slots 0–3 for four accounts | `results/entry_slot_audit.csv` |

`script/recover_authorizations.py` is a **standalone single-transaction example**
that recovers authorizing account addresses from signed EIP-7702 tuples. It is
not required in the batch-processing pipeline because the collector already
performs signature recovery.

The saved `results/verified_abc_storage.json` was produced in an exploratory
historical-state check; no dedicated generator for that file is currently
included. Do not describe the entire repository as one-command reproducible.

Commands 1 and 3–7 query remote services and may take time, hit rate limits,
or incur usage costs. The collection script overwrites its two pilot CSV files;
run it only when a fresh collection is intended. The scripted analyses also
write their corresponding result CSVs.

## Historical execution traces

The relevant transactions are:

- Successful initialization (block 25,604,757):
  `0xcf593c4003be9a20b11255b9b5b40cbd660aec37200953ac525ebf68cfe03475`
- Reverted initialization (block 25,604,759):
  `0x6000c242bd517962188d2d214873b32ea7ffb2b61349d2bf8bd75d0c30437aa6`

Reproduce them using Foundry's `cast run` and an archive-capable endpoint:

```bash
source .env
cast run 0xcf593c4003be9a20b11255b9b5b40cbd660aec37200953ac525ebf68cfe03475 --rpc-url "$ALCHEMY_RPC_URL"
cast run 0x6000c242bd517962188d2d214873b32ea7ffb2b61349d2bf8bd75d0c30437aa6 --rpc-url "$ALCHEMY_RPC_URL"
```

The second command is **expected to report failure**: the inner
`initialize(address)` reverted with `Already initialized`. The EIP-7702
code-delegation change nevertheless remained applied. Saved replay outputs
are in `results/traces/`. Replaying earlier transactions in those blocks
can be expensive or slow; `cast run --quick` would skip prior transactions
and is not a reliable substitute when confirming the historical revert.

## Reading the results correctly

- `mainnet_7702_pilot.csv` contains **authorization tuples**, not a list of
  confirmed state changes or successful execution results. Transaction
  senders can relay authorizations signed by other accounts.
- `verified_7702_switches.csv` contains **end-of-block code/state snapshots**.
  Multiple changes within a block may not be visible.
- `transition_storage_classification.csv` compares **storage roots** and
  static opcode counts. Equal nonempty roots indicate equal storage state at
  the compared snapshots; they do not imply a collision.
- The static opcode scan is not a full control-flow or storage-layout analysis.
- `audit_entry_slots.py` observes **only slots 0–3** in four selected accounts.
  Zero values do not prove empty account storage, nor does the scan exclude
  collisions in mappings, dynamic arrays, or hashed/namespaced slots.
- The historical fork tests change delegation **locally** to deliberately
  constructed wallet implementations. They do not assert that mainnet users
  made those migrations or that Coinbase/MetaMask were exploited.
