# EIP-7702 Redelegation: Storage and Permissions

This is my project for CSCI-GA.3033-078 (Cryptocurrencies and Decentralized Ledgers) at NYU.

EIP-7702 lets a normal Ethereum account (an EOA) run smart contract code. If the
account later switches to a different implementation, its storage stays exactly where
it was. I wanted to find out what goes wrong when a new implementation reads storage
that an old one wrote. To do that I wrote Foundry tests, looked at 300 blocks of
Ethereum mainnet, and reviewed how Coinbase and MetaMask deal with the problem, using their code, docs
and audit reports.

## What I wanted to find out

- What happens when two implementations read the same account storage differently?
- Can old permissions or initialization state survive a redelegation?
- Which defenses actually help against storage collisions and replay problems?
- What can I really verify on mainnet about state persistence and implementation
  switching?

## Repo layout

- `src/`: the wallet contracts I used in the experiments
- `test/`: Foundry tests (some local, some fork mainnet)
- `script/`: scripts I used to collect and analyze the mainnet data
- `research/`: my notes on Coinbase, MetaMask and the mainnet pilot
- `docs/references.md`: sources, pinned commits and the audit reports I read
- `results/`: saved outputs from the scripts and tests
- `docs/reproducibility.md`: script order, inputs, outputs and RPC requirements

## Test results

All 22 Foundry tests pass. They are split into four suites:

- `RedelegationTest` (9): collisions, persistence, A to B to A, cleanup
- `ImprovementsTest` (5): storage isolation, authorization and nonce interactions
- `MainnetInformedMigrationTest` (3): forked mainnet state and hypothetical migrations
- `ERC7779StudyTest` (5): storage base registry, a compatibility check that fails
  closed, cleanup that keeps the nonce vs cleanup that resets it, and unauthorized
  initialization

The ERC-7779 tests run on my own study contracts, which follow the draft. They are not
a full compliance test, and they say nothing about real wallets.

The forked tests start from real account state, but the implementations they migrate
to are ones I made up. They do not show an exploit in a deployed wallet.

## Mainnet pilot

I looked at 300 consecutive blocks, 25,604,639 to 25,604,938. What I found:

- 2,356 EIP-7702 authorization tuples
- 1,834 distinct authorizing accounts
- 12 accounts with verified switches between nonzero implementations
- 16 verified transitions
- 12 transitions with unchanged, nonempty storage roots
- 2 transitions with unchanged, empty storage
- 2 transitions where the storage root changed

One sweeper-family case shows old state affecting a later setup call. When I replayed
the transaction, `initialize` reverted with "Already initialized", but the account's
new delegation stayed applied.

I also checked slots 0 to 3 for four accounts that switched through several delegates
(15 observations in total). In all of them, slot 0 held a destination address plus a
flag byte and never changed. Only one delegate (0x0969) laid out slot 0 differently
from the sweeper family. The one call into that account while 0x0969 was active
reverted before it read slot 0, so that overlap was never used. The call also ran with
no caller check on its path. That is a different risk from storage layout, but it
seemed worth noting.

I did not find an exploited cross-layout collision on mainnet. The sample is small and
clustered, so it can't tell us how common redelegation is on Ethereum overall.

The full evidence and limits are in `research/onchain_pilot.md`.

## Running the tests

You need Foundry (`forge`, `cast`), Python 3, and an Ethereum archive RPC endpoint for
the forked tests.

```bash
git submodule update --init --recursive
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Put your own mainnet RPC URL in `.env`, then run:

```bash
source .env
forge test --summary
```

The forked tests need historical state from the RPC endpoint. The script order, trace
commands and slot check are in [`docs/reproducibility.md`](docs/reproducibility.md).
Heads up: rerunning the whole collection can use a lot of provider credits.

## What this project does not claim

- The mainnet part is read-only.
- Some of the activity looks like sweeper contracts.
- Persistent storage is not a vulnerability by itself.
- Similar opcodes do not prove two contracts have the same owner.
- The migration examples are constructed scenarios.
- I am not claiming that Coinbase or MetaMask wallets were exploited.

## AI assistance

I used AI assistants to help draft parts of the code (the ERC-7779 study contracts and
tests, and some scripts) and the docs, with my professor's permission. I ran the tests
and scripts myself and checked the results.

## References

- EIP-7702: https://eips.ethereum.org/EIPS/eip-7702
- ERC-7201: https://eips.ethereum.org/EIPS/eip-7201
- ERC-7779: https://eips.ethereum.org/EIPS/eip-7779

The full list, including the pinned Coinbase and MetaMask commits and the audit
reports, is in [`docs/references.md`](docs/references.md).

## AI assistance

I used AI tools while working on this project: GitHub Copilot in VS Code, Cursor and Claude. They helped with debugging, writing and adjusting the Solidity tests and Python scripts, data analysis, and drafting and editing documentation and slides. The research question, experiment design, interpretation of the results and the final report are my own. I ran and reviewed all code and results myself.
