# EIP-7702 Redelegation: Storage and Permission Security

A graduate-level security study of persistent account state across
EIP-7702 implementation changes, combining Foundry experiments,
Ethereum Mainnet observations, and wallet architecture analysis.

## Research questions

- What happens when successive delegated implementations interpret
  the same account storage differently?
- Can old permissions or initialization state persist across redelegation?
- Which mitigations reduce storage collisions and replay risks?
- What state persistence and implementation switching can be
  independently verified on Ethereum Mainnet?

## Project structure

- `src/` — Experimental Solidity wallet implementations
- `test/` — Controlled and historical-fork Foundry tests
- `script/` — Authorization collection and empirical analysis
- `research/` — Coinbase, MetaMask and Mainnet case studies
- `results/` — Curated, reproducible analysis evidence
- `docs/reproducibility.md` — Data pipeline, exact inputs/outputs and RPC requirements

## Experimental results

22 Foundry tests passing across four suites:
- `RedelegationTest` (9): collisions, persistence, A-B-A and cleanup
- `ImprovementsTest` (5): storage isolation, authorization and nonce interactions
- `MainnetInformedMigrationTest` (3): historical fork and hypothetical migration
- `ERC7779StudyTest` (5): append-only base registry, fail-closed compatibility policy,
  nonce-preserving vs nonce-resetting cleanup, and unauthorized initialization

The ERC-7779 examples are **ERC-7779-inspired study implementations**,
not a full compliance test or a study of deployed wallet vulnerabilities.

The historical-fork experiments use real account state but test
hypothetical destination implementations. They do not demonstrate
an exploit in a deployed wallet.

## Ethereum Mainnet pilot

Sample: 300 consecutive blocks, 25,604,639–25,604,938.

- 2,356 EIP-7702 authorization tuples
- 1,834 distinct authorizing accounts
- 12 accounts with verified changes between nonzero implementations
- 16 verified nonzero implementation transitions
- 12 transitions with unchanged, nonempty storage roots
- 2 transitions with unchanged, empty storage
- 2 transitions where the storage root changed

A sweeper-family case study confirms that persistent initialization
state affected a subsequent setup operation. Historical execution
replay produced an "Already initialized" revert, while the account's
new EIP-7702 delegation remained applied.

No exploited mainnet cross-layout storage collision was established.
These observations are not representative Ethereum-wide prevalence
estimates.

See `research/onchain_pilot.md` for detailed evidence and limitations.

## Reproducing the tests

Requirements:
- Foundry (forge and cast)
- Python 3 with pip
- Ethereum archive RPC access for historical-fork tests

Install dependencies after cloning:

```bash
git submodule update --init --recursive
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your own Ethereum Mainnet RPC endpoint.

```bash
source .env
forge test --summary
```

The mainnet-fork tests require historical state access from the configured RPC endpoint.
For the exact mainnet collection and analysis sequence, input/output files,
trace reproduction, and limited slot-level audit, see
[`docs/reproducibility.md`](docs/reproducibility.md).
Running the full collection again may consume substantial provider credits.

## Security scope

- Mainnet observations are read-only.
- Some observed activity is consistent with sweeper-contract behavior.
- Persistent storage does not by itself imply a vulnerability.
- Static opcode similarity does not prove common ownership.
- Mainnet-informed migration examples are constructed scenarios.
- No claim of exploitation of Coinbase or MetaMask wallets is made.

## References

- EIP-7702: https://eips.ethereum.org/EIPS/eip-7702
- ERC-7201: https://eips.ethereum.org/EIPS/eip-7201
- ERC-7779: https://eips.ethereum.org/EIPS/eip-7779

See the research documents for implementation-specific sources.
