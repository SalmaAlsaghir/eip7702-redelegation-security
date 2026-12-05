# Reproducing my results

Run everything from the repo root. The files in `results/` are a saved snapshot of what
I got, so you don't need to rerun every RPC query to check my work.

## Setup and local tests

You need Python 3, Foundry (`forge`, `cast`), and a mainnet RPC endpoint that can serve
**historical state**. `lib/forge-std` is a git submodule.

```bash
git submodule update --init --recursive
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `ALCHEMY_RPC_URL` in your local `.env` to an archive-capable mainnet RPC URL. Please
don't commit `.env` or paste the URL anywhere public. The variable name is a leftover
from when I started with Alchemy. Any provider works if it supports the RPC methods
below.

```bash
source .env
forge test --summary
```

You should see **22 passing tests**: `RedelegationTest` (9), `ImprovementsTest` (5),
`MainnetInformedMigrationTest` (3) and `ERC7779StudyTest` (5). The fork tests use block
`25604759` and need `eth_getCode` and historical storage access. The other suites run
locally. The tests only check the scenarios I wrote. They don't prove anything about
wallets in general.

## Data and scripts

My sample is Ethereum mainnet blocks **25,604,639 to 25,604,938** (300 consecutive
blocks on July 24, 2026). The first script uses the public RPC URL hardcoded in
`script/collect_7702.py`. The later scripts use `ALCHEMY_RPC_URL`, and some of them also
need `eth_getProof` and `eth_call`.

### Order and outputs

| Order | Command | Input | Output |
|---|---|---|---|
| 1 | `python script/collect_7702.py --start 25604639 --blocks 300` | Full blocks and EIP-7702 authorization lists from public RPC | `results/mainnet_7702_pilot.csv`, `results/mainnet_7702_blocks_pilot.csv` |
| 2 | `python script/analyze_7702.py` | Authorization CSV | Prints a summary of candidate redelegations, writes no file |
| 3 | `python script/verify_7702_onchain.py` | Authorization CSV, archive `eth_getCode` and `eth_getProof` | `results/verified_7702_switches.csv` |
| 4 | `python script/fingerprint_delegates.py` | Verified switches, delegate bytecode | `results/delegate_bytecode_fingerprints.csv` |
| 5 | `python script/scan_storage_opcodes.py` | Fingerprints, delegate bytecode | `results/delegate_storage_opcodes.csv` |
| 6 | `python script/analyze_delegate_storage.py` | Verified switches, opcode scan, historical storage and getter calls | `results/delegate_getter_probes.csv`, `results/transition_storage_classification.csv` |
| 7 | `python script/finalize_7702_pilot.py` | Collection CSV, classified transitions, transaction and receipt calls | `results/7702_case_transactions.csv` and a printed event analysis |
| Extra | `python script/audit_entry_slots.py` | Verified switches, historical code and slots 0 to 3 for four accounts | `results/entry_slot_audit.csv` |
| Extra | `python script/inspect_delegate_slots.py` | Bytecode of 0x0969, 0x88cf and 0x0727 at block 25604897 | Prints the instructions before each SLOAD and SSTORE, saved to `results/delegate_slot_inspection.txt` |
| Extra | `python script/inspect_0969_window.py` | 0x0969 bytecode, blocks 25604896 to 25604903 | Function selectors and the transactions touching account 0xd667, saved to `results/delegate_0969_inspection.txt` |
| Extra | `python script/trace_0969_tx.py` | Transaction `0x0f296bf344db14dd933ebeffd3a9f4ecee0f5c9950576e6596f660a9adb42f01` | Status, call tree and storage reads, saved to `results/delegate_0969_tx_trace.txt` |
| Extra | `python script/inspect_0969_depth1.py` | Same transaction | Environment, comparison and call opcodes run by the account's own code, saved to `results/delegate_0969_depth1.txt` |

The four "Extra" inspection scripts only print to the console. I saved their output with
`tee`, for example `python script/trace_0969_tx.py 2>&1 | tee results/delegate_0969_tx_trace.txt`.

`script/recover_authorizations.py` is a single-transaction example that recovers the
signer of an EIP-7702 tuple. The pipeline doesn't need it, because the collector already
recovers signers.

`results/verified_abc_storage.json` came from an early historical-state check, and I
never added a script for it to the repo. So the whole project is not one-command
reproducible.

Scripts 1 and 3 to 7 call remote services. They can be slow, hit rate limits or cost
credits. Script 1 overwrites its two CSV files, so only run it if you want a fresh
collection. The other scripts also overwrite their own output files.

## Historical traces

These are the two transactions behind the "Already initialized" case:

- Successful initialization, block 25,604,757:
  `0xcf593c4003be9a20b11255b9b5b40cbd660aec37200953ac525ebf68cfe03475`
- Reverted initialization, block 25,604,759:
  `0x6000c242bd517962188d2d214873b32ea7ffb2b61349d2bf8bd75d0c30437aa6`

You can replay them with `cast run` and an archive endpoint:

```bash
source .env
cast run 0xcf593c4003be9a20b11255b9b5b40cbd660aec37200953ac525ebf68cfe03475 --rpc-url "$ALCHEMY_RPC_URL"
cast run 0x6000c242bd517962188d2d214873b32ea7ffb2b61349d2bf8bd75d0c30437aa6 --rpc-url "$ALCHEMY_RPC_URL"
```

The second command should **report a failure**. The inner `initialize(address)` call
reverted with `Already initialized`, but the change of delegated code still stayed
applied. My saved replay outputs are in `results/traces/`. Replaying the earlier
transactions in those blocks can be slow. `cast run --quick` skips them, but I wouldn't
trust it to confirm this revert.

## How to read the results

- `mainnet_7702_pilot.csv` lists **authorization tuples**. It is not a list of confirmed
  state changes. A transaction sender can relay an authorization that someone else
  signed.
- `verified_7702_switches.csv` has **end-of-block snapshots** of code and state. If
  several changes happen inside one block, they won't show up.
- `transition_storage_classification.csv` compares **storage roots** and static opcode
  counts. Equal nonempty roots mean the storage matched at the two snapshots. They don't
  mean there was a collision.
- The opcode scan is not a full control-flow or storage-layout analysis.
- `audit_entry_slots.py` only looks at **slots 0 to 3** of four accounts. Zeros there
  don't mean the account storage is empty, and the scan can't rule out collisions in
  mappings, dynamic arrays or hashed slots.
- For 0x0969, I read the slot key from short instruction windows, not a full
  disassembly. I only traced one transaction, so I never exercised the other functions
  of 0x0969.
- The forked tests switch the delegation **locally** to wallet contracts I wrote. They
  don't show that mainnet users made those migrations or that Coinbase or MetaMask were
  exploited.
