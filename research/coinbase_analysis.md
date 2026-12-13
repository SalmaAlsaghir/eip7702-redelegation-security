# Case Study 1: Coinbase EIP-7702 Proxy

## 1. Source information

- Repository: https://github.com/base/eip-7702-proxy
- Commit: 80a4cd29f2ec38764d733e61e9c99923eb3230e5
- Main contract: EIP7702Proxy
- Supporting contracts: NonceTracker, CoinbaseSmartWalletValidator
- Scope: I looked at storage management, implementation changes, authorization,
  replay protection and redelegation, using the code, tests, docs and audit reports.

## 2. Architecture

The EOA delegates through EIP-7702 to EIP7702Proxy. The proxy then uses an ERC-1967
implementation slot to pick the wallet implementation. So there are two separate
levels of delegation:

1. EIP-7702: EOA -> EIP7702Proxy
2. ERC-1967 proxy: EIP7702Proxy -> wallet implementation

The first one changes the EOA's delegation designator. The second one changes which
implementation the proxy uses.

## 3. Implementation authorization

Source: src/EIP7702Proxy.sol, lines 74-109
Function: setImplementation()

The proxy builds an authorization hash from:

- the type hash
- the chain ID, or zero if cross-chain replay is enabled
- the proxy identity
- an external nonce
- the current implementation
- the new implementation
- a hash of the initialization calldata
- the validator address
- the signature expiry

The recovered signer has to match the delegated EOA address. After that, the contract
upgrades the implementation, runs the optional initialization calldata, and validates
the new state.

Security benefit: the signature ties the authorization to one specific account, one
implementation transition and one initialization payload.

Limitation: cross-chain replay can be turned on explicitly, and the security also
depends on which implementation and validator get chosen.

## 4. Replay protection

Source: src/NonceTracker.sol, lines 11-24

The contract stores:

    mapping(address account => uint256 nonce) public nonces;

`useNonce()` increments the nonce for `msg.sender`. The nonce lives in the external
NonceTracker contract, not in the delegated EOA's wallet storage.

Security benefit: a storage collision inside the EOA can't directly overwrite the
nonce that NonceTracker keeps.

How this compares to my experiment: my WalletACleanup keeps its nonce in slot 1, and
WalletB uses slot 1 as adminActions. My testNonceCollisionInvalidatesCleanup shows how
that incompatible layout can invalidate a signed cleanup.

Limitation: the external tracker only protects signatures that actually use it. Other
wallet-level permissions can still be hit by unrelated storage or authorization
problems.

## 5. State validation

Sources:
- src/EIP7702Proxy.sol, lines 103-109
- src/validators/CoinbaseSmartWalletValidator.sol, lines 25-30

After the implementation is initialized, the proxy calls `validateAccountState()`.
CoinbaseSmartWalletValidator checks two things:

1. The selected implementation matches the supported Coinbase Smart Wallet
   implementation.
2. `nextOwnerIndex()` is nonzero, which means owner initialization happened.

If both pass, the validator returns a success constant.

Security benefit: the upgrade can be reverted if the resulting account doesn't meet
the validator's expected conditions.

Limitation: these checks don't prove there are no storage collisions, unexpected
permissions or stale state. The guarantees depend on whichever validator is supplied.

## 6. Storage and redelegation

The proxy uses ERC-1967 implementation storage. The repository README says it
supports A -> B -> A delegation patterns.

But changing the implementation doesn't generally mean every old wallet storage slot
gets erased. The external nonce tracker is independent of the account's ordinary
storage, but other wallet state needs its own analysis.

Status: I identified the source-level mechanisms. I then checked the test coverage in
section 11, and the tests I reviewed don't cover A -> B -> A cleanup.

## 7. Comparison with my prototype

| Property | My prototype | Coinbase proxy |
| --- | --- | --- |
| EIP-7702 support | Foundry Prague tests | EIP-7702 proxy |
| Implementation selection | Direct A/B redelegation | ERC-1967 proxy |
| Storage isolation | ERC-7201 experimental wallet | ERC-1967 implementation slot |
| Upgrade signatures | Simplified account-bound signatures | Structured transition-specific hash |
| Replay nonce | EOA storage slot 1 | External NonceTracker |
| Post-upgrade checks | Test assertions | Configurable state validator |
| Cleanup | Explicit local permission clearing | Implementation-specific, not universal |

## 8. Critical analysis

Coinbase handles several problems I saw in my controlled experiments, especially local
nonce corruption, unauthorized implementation changes and missing initialization.

That doesn't mean arbitrary third-party wallet implementations can safely share or
migrate all account storage.

Some distinctions I want to keep straight:

- ERC-1967 is not the same thing as ERC-7201.
- External nonce tracking doesn't remove stale permissions.
- The validator checks selected invariants, not all storage.
- A proxy implementation change is different from an EIP-7702 redelegation.
- A clean audit doesn't prove there are no bugs.

I haven't found an exploitable vulnerability in Coinbase.

## 9. Tests and audits

- Repository test directory: test/
- Audit directory: audits/

Audit reports available:
- Cantina-February-2025.pdf
- Cantina-March-2025.pdf
- Cantina-Competition-April-2025.pdf

What I set out to do here, and where it ended up:
- Identify tests covering nonce replay: done in section 11.
- Identify tests covering invalid initialization: done in section 11.
- Identify A -> B -> A test cases: done in section 11 (no comprehensive cleanup test).
- Examine audit findings and their resolution status: done in section 12.
- Record what remains untested or uncertain: see sections 11 and 15.

Missing tests are not proof of a vulnerability.

## 10. Research relevance

This implementation gives me a real-world comparison for my controlled EIP-7702
storage-collision experiments.

Main question: how do storage isolation, external replay-protection state and
post-upgrade validation interact during a wallet migration?

I wrote this section before the reviews in sections 11 and 12. The analysis is still
preliminary, because I haven't run Coinbase's test suite myself.

## 11. Test coverage review

Reviewed at commit: 80a4cd29f2ec38764d733e61e9c99923eb3230e5

### Signature and replay protection

Source: test/EIP7702Proxy/setImplementation.t.sol

Relevant tests:
- test_reverts_whenSignatureReplayedWithSameNonce
- test_reverts_whenSignatureUsesWrongNonce
- test_reverts_whenSignatureUsesWrongCurrentImplementation
- test_reverts_whenSignatureReplayedWithDifferentProxy
- test_reverts_whenSignatureReplayedWithDifferentImplementation
- test_reverts_whenSignatureReplayedWithDifferentArgs
- test_reverts_whenSignatureReplayedWithDifferentValidator
- test_reverts_whenPastSignatureExpiry

These tests cover replay prevention, transition-specific authorization, parameter
binding and signature expiry.

### External nonce tracking

Source: test/NonceTracker.t.sol

Relevant tests:
- test_nonces_initialNonceIsZero
- test_useNonce_incrementsNonce_afterVerification
- test_nonces_maintainsCorrectNonce_afterMultipleIncrements
- test_nonces_tracksNoncesIndependently_forDifferentAccounts

These check initialization, increments, and that different accounts have separate nonce
entries.

### State validation and implementation changes

Sources:
- test/EIP7702Proxy/setImplementation.t.sol
- test/EIP7702Proxy/delegate.t.sol
- test/CoinbaseSmartWalletValidator.t.sol

Relevant tests:
- test_reverts_whenImplementationDoesNotMatchValidator
- test_reverts_whenValidatorReturnsWrongMagicValue
- test_reverts_whenImplementationChangesItsOwnImplementation
- test_continues_delegating_afterUpgrade
- test_reverts_whenWalletHasNoOwners

These cover implementation transitions and specific post-upgrade validation
conditions.

The test excerpts I reviewed don't establish comprehensive A -> B -> A cleanup or safe
arbitrary storage migration.

The test names and the source I read show what the tests are meant to cover. I didn't
run Coinbase's full upstream test suite.

## 12. Historical security audit review

Audits:
- Cantina-February-2025.pdf
- Cantina-March-2025.pdf
- Cantina-Competition-April-2025.pdf

These reports review older revisions. Their findings shouldn't automatically be treated
as present-day vulnerabilities.

### February 2025

Reviewed commit: 9c0c9e62
Review period: February 4 to 5, 2025. The report itself is dated April 25, 2025.

Reported:
- 1 high
- 3 medium
- 3 low
- 4 informational

Relevant findings:

HIGH: Reusable initialization signatures could force a wallet back to an earlier
implementation after migration.
Resolution: Coinbase added external nonce tracking. Cantina marked the fix verified.

MEDIUM: A generic ERC-7201 initialization namespace could conflict with another
implementation that used the same identifier.
Resolution: Coinbase removed the initialization flag. Cantina marked this finding fixed.

LOW: Redelegating to another ERC-1967 proxy could reuse old implementation-slot state
and bypass proxy assumptions.
Resolution: mitigation through off-chain monitoring and recovery was discussed, and
important limitations were acknowledged. Coinbase added a `resetImplementation`
endpoint, but Cantina pointed out that resetting the implementation slot alone is not
enough because the owners need to be reset too. Coinbase said it would handle that in a
later version and the finding stayed Acknowledged, so I don't treat it as fixed.

INFORMATIONAL (3.4.1): Cantina says there is no real way to enforce removal of EOA
storage left over from an old delegate when a user sets a new one, and it mentions
ERC-7779 as a possible way forward. Coinbase acknowledged it and left it to block
explorers and the new delegate to clear storage. This is the closest outside statement
of the problem my project looks at.

The report's summary also says several issues were not fully resolved and recommends
another review before production.

The other findings were about ERC-1271 signature behavior, receive-function
compatibility and signature formatting.

### March 2025

Reviewed commit: 358ab76f

Reported:
- 1 low
- 3 informational

LOW: The chosen validator might not enforce invariants that fit the selected
implementation.
Resolution: implementation-specific validation and a success magic value were added.
Cantina marked it fixed.

INFORMATIONAL: Cross-chain signatures need compatible nonce sequences, implementation
histories and addresses.
Resolution: acknowledged. Cross-chain signing stayed available as an explicit option.

### April 2025 competition

Competition: March 20-25, 2025
Report: April 13, 2025

Reported:
- 2 medium
- 2 low
- 5 informational

The report gives details for the two medium findings.

MEDIUM: Chain-agnostic signatures assume that the contracts they reference at the same
addresses are trustworthy across chains. This can fail if an address resolves to
different code, or to different trust assumptions, on another chain. The repository I
checked out describes deterministic deployments, but that doesn't establish universal
cross-chain safety.

MEDIUM: Upgrade signatures had no expiration check in the audited historical revision.
What I see in the current source: `EIP7702Proxy.setImplementation()` takes an expiry
parameter and reverts if `block.timestamp >= expiry`. So the expiry issue is addressed
in the source I examined.

The low and informational findings from the competition are counted here, but the
report doesn't list their details.

## 13. Comparison with my research experiments

- Experiment: A -> B -> A stale permissions.
  Audit connection: the February high-severity initialization replay.
- Experiment: ERC-7201 storage isolation.
  Audit connection: the February generic-namespace collision concern.
- Experiment: nonce collision invalidates the cleanup signature.
  Audit connection: Coinbase's external NonceTracker mitigation.
- Experiment: authenticated initialization.
  Audit connection: signature binding, expiry and replay tests.
- Experiment: different implementation storage layouts.
  Audit connection: redelegation into another ERC-1967 proxy.

These are related mechanisms, not identical attack traces.

## 14. Preliminary conclusions

1. Storage persistence creates risks beyond direct slot collisions, including
   initialization replay and stale state.
2. ERC-7201 reduces accidental layout collisions when the namespaces are chosen and
   implemented correctly.
3. External replay-protection storage can keep upgrade nonces safe from arbitrary
   changes to EOA-local storage.
4. Post-upgrade validation is useful, but it only enforces the checks the selected
   validator implements.
5. Signature-based implementation transitions need context binding, replay protection
   and a sensible expiry.
6. You can't infer compatibility between different wallet implementations from ERC-1967
   or ERC-7201 alone.
7. My experiments reproduce selected failure mechanisms. They are not previously
   undisclosed Coinbase vulnerabilities.

## 15. Remaining questions

- What happens to implementation-specific permission mappings after a real EIP-7702
  A -> B -> A redelegation?
- Can cleanup mechanisms leave stale access-control state?
- Which wallet implementations expose ERC-7779-style migration hooks or historical
  storage-base information? (A text search of this repository's src/ for ERC-7779 names
  found nothing.)
- How often does redelegation between different implementations actually happen
  on-chain? (My 300-block mainnet pilot only gives a small, clustered sample.)
- Which protections depend on off-chain wallet software?

These questions guided my other case studies.
