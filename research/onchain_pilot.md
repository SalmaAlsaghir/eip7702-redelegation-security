# EIP-7702 Mainnet Pilot — Empirical Results

## Dataset
- Network: Ethereum Mainnet
- Block range: 25,604,639–25,604,938 (300 blocks)
- Authorization tuples: 2356
- Unique authorizing EOAs: 1834
- Accounts with confirmed distinct nonzero delegations: 12
- Verified implementation transitions: 16

## Storage outcome
- Unchanged, nonempty: 12
- Unchanged, empty: 2
- Changed storage root: 2
- Unknown: 0

## Implementation classification
- Implementations scanned: 11
- Implementations containing direct SLOAD or SSTORE: 5
- Both implementations contain storage opcodes: 2
- Only one contains storage opcodes: 7
- Neither contains direct storage opcodes: 7

## Key case studies

### A → B → C redelegation
Account: 0x95015e8fd43e23d87a536cbfa42ddbac3a0293a4

Three distinct implementation addresses were confirmed using
historical eth_getCode. The storage root remained nonempty and
unchanged across the observed transitions.

### Shared forwarding-storage layout
Accounts:
- 0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02
- 0xcce3dad4ced92322712933f4bdcaf4b0711c0e10

Both delegated implementations expose destination() and contain
instructions accessing slot 0. Historical eth_call confirms that
destination() returns the low 20 bytes of slot 0.

This is evidence of compatible interpretation of one storage
field, NOT a demonstrated storage collision.

### Reverted transaction with persistent delegation
Account: 0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02
Block: 25,604,759

The authorization transaction reverted, but historical account
code confirmed the delegation update. This is consistent with
EIP-7702 authorization processing semantics.

## Limitations
- A 300-block convenience sample is not Ethereum-wide prevalence.
- Candidate authorization tuples are not equivalent to applied state changes.
- Storage-root equality is expected protocol behavior, not proof of risk.
- Opcode presence does not establish reachable behavior or slot semantics.
- The examined transitions include probable forwarding/sweeper activity.
- No exploitable mainnet storage-collision vulnerability was established.
- The historical code/storage snapshots are not exhaustive storage-layout
  audits. A read-only entry-slot check (results/entry_slot_audit.csv,
  15 observations) of accounts 0x7869..., 0x9501..., 0xd667... and 0x2b33...
  found slot 0 nonzero (flag byte plus 20-byte destination), slots 1-3 zero,
  and slot 0 unchanged across 3-4 delegate changes per account. This covers
  slots 0-3 only. It cannot rule out hashed-slot or mapping collisions, and
  it does not show which intermediate delegates read slot 0.
- Only the examined forwarding-family pair was assessed for compatible
  interpretation of its slot-0 destination field.
- Synthetic Foundry tests establish possible failure modes, not
  vulnerabilities in the observed mainnet implementations.

## Evidence
- results/mainnet_7702_pilot.csv
- results/verified_7702_switches.csv
- results/transition_storage_classification.csv
- results/delegate_storage_opcodes.csv
- results/delegate_getter_probes.csv
- results/7702_case_transactions.csv
- Reproduce current test results using `forge test --summary` (22 tests).
- See `docs/reproducibility.md` for the pipeline and slot-level follow-up.

## Execution Trace Validation: Persistent Initialization State

### Successful setup — block 25604757
- Account: 0xcce3dad4ced92322712933f4bdcaf4b0711c0e10
- Transaction: 0xcf593c4003be9a20b11255b9b5b40cbd660aec37200953ac525ebf68cfe03475
- Execution: setupForwarding -> initialize(address) -> success
- Slot 0 changed from zero to a packed destination address and flag 1.
- A ForwardingSetup event was emitted successfully.

### Reverted setup — block 25604759
- Account: 0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02
- Transaction: 0x6000c242bd517962188d2d214873b32ea7ffb2b61349d2bf8bd75d0c30437aa6
- Execution: setupForwarding -> initialize(address) -> revert "Already initialized".
- The account already contained the destination address and flag 1.
- Its delegated implementation changed from 0x88cf... to 0xfc2c...
  despite the outer transaction reverting.
- The attempted ForwardingSetup event was rolled back.

### Interpretation
The execution trace establishes that persisted initialization state
affected behavior following redelegation. The exact initialization
guard condition has not been confirmed through source-level analysis.

Both observed storage-accessing implementations appear to share
compatible destination storage semantics. No mainnet cross-layout
storage collision or exploit was demonstrated.

### Evidence
- results/traces/setup_success.txt
- results/traces/setup_reverted.txt
- Historical eth_getCode and eth_getStorageAt observations
- EIP-7702: https://eips.ethereum.org/EIPS/eip-7702

## Mainnet-Informed Fork Experiment
Three additional Foundry tests passed:
- Historical account code and storage match mainnet.
- A hypothetical slot-0 owner wallet inherits the stored destination.
- A hypothetical namespaced wallet does not inherit that owner.

These are constructed migration scenarios, not observed attacks
against deployed wallet implementations.

Current Foundry results: 22 passing tests across four suites, 0 failures.
Five additional ERC-7779-inspired tests compare storage-base registration,
fail-closed migration checks, nonce-preserving and nonce-resetting cleanup,
and authorization requirements. These tests use study implementations, not
production wallets or a full ERC-7779 compliance suite.
