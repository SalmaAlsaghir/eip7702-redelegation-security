# EIP-7702 Mainnet Pilot: Empirical Results

## Dataset

- Network: Ethereum Mainnet
- Block range: 25,604,639 to 25,604,938 (300 blocks)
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

### A -> B -> C redelegation

Account: 0x95015e8fd43e23d87a536cbfa42ddbac3a0293a4

I confirmed three distinct implementation addresses using historical `eth_getCode`. The
storage root stayed nonempty and unchanged across the transitions I observed.

### Shared forwarding-storage layout

Accounts:
- 0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02
- 0xcce3dad4ced92322712933f4bdcaf4b0711c0e10

Both delegated implementations expose `destination()` and contain instructions that
access slot 0. A historical `eth_call` confirms that `destination()` returns the low 20
bytes of slot 0.

This is evidence that the two implementations read one storage field the same way. It
is NOT a demonstrated storage collision.

### Reverted transaction with persistent delegation

Account: 0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02
Block: 25,604,759

The authorization transaction reverted, but the historical account code shows the
delegation update still happened. This matches how EIP-7702 processes authorizations.

## Limitations

- A 300-block convenience sample doesn't tell us how common this is on Ethereum overall.
- Candidate authorization tuples are not the same as applied state changes.
- Equal storage roots are expected protocol behavior, not proof of risk.
- Opcode presence doesn't establish reachable behavior or slot semantics.
- The transitions I examined include probable forwarding or sweeper activity.
- I didn't establish an exploitable mainnet storage-collision vulnerability.
- The historical code and storage snapshots are not exhaustive storage-layout audits. I
  also ran a read-only entry-slot check (results/entry_slot_audit.csv, 15
  observations) on accounts 0x7869..., 0x9501..., 0xd667... and 0x2b33.... Slot 0 was
  nonzero (flag byte plus 20-byte destination), slots 1-3 were zero, and slot 0 stayed
  the same across 3-4 delegate changes per account. This only covers slots 0-3. It
  can't rule out hashed-slot or mapping collisions, and it doesn't show which
  intermediate delegates read slot 0 (see the last section for what I found out).
- I only assessed the forwarding-family pair for whether it reads the slot-0 destination
  field the same way.
- My Foundry tests show possible failure modes. They don't show vulnerabilities in the
  mainnet implementations I observed.

## Evidence

- results/mainnet_7702_pilot.csv
- results/verified_7702_switches.csv
- results/transition_storage_classification.csv
- results/delegate_storage_opcodes.csv
- results/delegate_getter_probes.csv
- results/7702_case_transactions.csv
- To reproduce the current test results, run `forge test --summary` (22 tests).
- See `docs/reproducibility.md` for the pipeline and the slot-level follow-up.

## Execution trace validation: persistent initialization state

### Successful setup, block 25604757

- Account: 0xcce3dad4ced92322712933f4bdcaf4b0711c0e10
- Transaction: 0xcf593c4003be9a20b11255b9b5b40cbd660aec37200953ac525ebf68cfe03475
- Execution: setupForwarding -> initialize(address) -> success
- Slot 0 changed from zero to a packed destination address and flag 1.
- A ForwardingSetup event was emitted successfully.

### Reverted setup, block 25604759

- Account: 0x2a757a8ec9f4271de6c5ba4fb1a2efe30384af02
- Transaction: 0x6000c242bd517962188d2d214873b32ea7ffb2b61349d2bf8bd75d0c30437aa6
- Execution: setupForwarding -> initialize(address) -> revert "Already initialized".
- The account already held the destination address and flag 1.
- Its delegated implementation changed from 0x88cf... to 0xfc2c... even though the
  outer transaction reverted.
- The attempted ForwardingSetup event was rolled back.

### Interpretation

The execution trace shows that stored initialization state changed the behavior after
the redelegation. I haven't confirmed the exact initialization guard condition by
reading the source.

Both storage-accessing implementations I observed seem to read the destination the same
way. I didn't demonstrate a mainnet cross-layout storage collision or an exploit.

### Evidence

- results/traces/setup_success.txt
- results/traces/setup_reverted.txt
- Historical `eth_getCode` and `eth_getStorageAt` observations
- EIP-7702: https://eips.ethereum.org/EIPS/eip-7702

## Mainnet-informed fork experiment

Three additional Foundry tests passed:

- Historical account code and storage match mainnet.
- A hypothetical slot-0 owner wallet inherits the stored destination.
- A hypothetical namespaced wallet does not inherit that owner.

These are constructed migration scenarios, not attacks I observed against deployed
wallet implementations.

Current Foundry results: 22 passing tests across four suites, 0 failures. Five of them
are ERC-7779-inspired tests that compare storage-base registration, fail-closed
migration checks, nonce-preserving and nonce-resetting cleanup, and authorization
requirements. They use my study implementations, not production wallets or a full
ERC-7779 compliance suite.

## Entry-slot audit and the 0x0969 case

I checked four accounts that I had flagged for slot-level review (0x7869, 0x9501,
0xd667, 0x2b33) at 15 block observations (results/entry_slot_audit.csv). In every
observation, slot 0 held a flag byte and a 20-byte destination, slots 1 to 3 were zero,
and slot 0 never changed across 3 or 4 delegate changes per account.

Of the seven intermediate delegates, five contain no SLOAD, SSTORE, DELEGATECALL or
CALLCODE, so they can't access account storage. 0x0727 uses the same slot-0 packing as
0x88cf and 0xfc2c (address in bytes 0 to 19, flag at byte 20). 0x0969 is the only
delegate with a different layout. Its storage operations are consistent with an address
variable in slot 0, bytes 0 to 19, which is where the sweeper family stores its
destination (results/delegate_slot_inspection.txt). I read the slot key from short
instruction windows, not from a full disassembly.

0x0969 was active on account 0xd667 at block 25604897. The only transaction with the
account as direct recipient in that window (0x0f29...2f01, type 4, sent by
0x71df...a645) reverted. It dispatched to selector 0x1cff79cd, made one external call
to 0xa68d... with selector 0x23b872dd, and reverted with "Call failed"
(results/delegate_0969_tx_trace.txt). The account's own code (depth 1) executed no
SLOAD or SSTORE, so the overlapping slot was never read. The only SLOAD in the trace
happened inside the callee. The delegation to 0x0969 persisted after the revert, which
matches EIP-7702 semantics.

The depth-1 trace also shows no CALLER, ORIGIN, ADDRESS or STATICCALL opcode before the
external call (results/delegate_0969_depth1.txt). So on this path no caller, origin or
signature-precompile check ran. That is a separate risk from storage layout. It doesn't
show who controlled the account or that anyone lost funds.

What this shows and what it doesn't: a layout overlap between two delegates existed in
real state, and the one call into that window didn't exercise it. I haven't established
any cross-layout reinterpretation, takeover or loss. I never exercised the other
functions of 0x0969.

## Forwarder classification (follow-up check)
Slot 0 and balance were read for all 12 accounts at their last observed
block and at latest (script/classify_forwarders.py,
results/forwarder_classification.csv).

- 11 of 12 accounts hold one of three shared slot-0 destinations
  (0x8863... x6, 0x810b... x3, 0x986b... x2). One account has an empty slot 0.
- All 24 balance readings are 0.0 ETH (rounded to 6 decimals).
- Four accounts follow the same two-step chain to 0xfc2c, 1 to 5 blocks
  per step. Four accounts had 0x88cf installed in block 25,604,750.
- At latest, 7 accounts use a newer delegate (0x8332...) and some slot-0
  destinations changed, so these operators kept redelegating.
- The destination getter was verified only for 0x88cf and 0xfc2c. For other
  delegates slot 0 is the raw value.

Reading: the sample is dominated by automated forwarder-style accounts.
This is consistent with sweeping of compromised wallets and also with a
legitimate custody or forwarding service. The data cannot separate the two.
The pilot shows that redelegation with persistent storage occurs. It does
not show how user wallets behave during migration.
