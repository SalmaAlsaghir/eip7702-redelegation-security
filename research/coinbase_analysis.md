# Case Study 1: Coinbase EIP-7702 Proxy

## 1. Source Information

Repository: https://github.com/base/eip-7702-proxy

Commit:
80a4cd29f2ec38764d733e61e9c99923eb3230e5

Implementation: EIP7702Proxy
Supporting contracts: NonceTracker, CoinbaseSmartWalletValidator

Scope: Storage management, implementation changes,
authorization, replay protection, and redelegation.

## 2. Architecture

The EOA delegates through EIP-7702 to EIP7702Proxy.

The proxy uses an ERC-1967 implementation slot to select
the wallet implementation. This means there are two
separate levels of delegation:

1. EIP-7702: EOA -> EIP7702Proxy
2. ERC-1967 proxy: EIP7702Proxy -> wallet implementation

The first changes the EOA's delegation designator.
The second changes the implementation selected by the proxy.

## 3. Implementation Authorization

Source: src/EIP7702Proxy.sol, lines 74-109

Function: setImplementation()

The proxy constructs an authorization hash containing:

- Type hash
- Chain ID, or zero if cross-chain replay is enabled
- Proxy identity
- External nonce
- Current implementation
- New implementation
- Hash of initialization calldata
- Validator address
- Signature expiry

The recovered signer must match the delegated EOA address.

The contract then upgrades the implementation, executes
optional initialization calldata, and validates the new state.

Security benefit:
The signature binds authorization to a specific account,
implementation transition, and initialization payload.

Limitation:
Cross-chain replay can be explicitly enabled. Security
also depends on the chosen implementation and validator.

## 4. Replay Protection

Source: src/NonceTracker.sol, lines 11-24

The contract stores:

mapping(address account => uint256 nonce) public nonces;

useNonce() increments the nonce associated with msg.sender.

The nonce is stored in the external NonceTracker contract,
rather than inside the delegated EOA's wallet storage.

Security benefit:
A storage collision inside the EOA cannot directly overwrite
the nonce maintained by NonceTracker.

Comparison with our experiment:
Our WalletACleanup stores its nonce in slot 1.
WalletB uses slot 1 as adminActions.

Our testNonceCollisionInvalidatesCleanup demonstrates how
this incompatible layout can invalidate a signed cleanup.

Limitation:
The external tracker specifically protects signatures that
use it. Other wallet-level permissions may remain vulnerable
to unrelated storage or authorization problems.

## 5. State Validation

Sources:
- src/EIP7702Proxy.sol, lines 103-109
- src/validators/CoinbaseSmartWalletValidator.sol,
  lines 25-30

After implementation initialization, the proxy invokes
validateAccountState().

The CoinbaseSmartWalletValidator checks:

1. The selected implementation matches the supported
   Coinbase Smart Wallet implementation.
2. nextOwnerIndex() is nonzero, indicating owner
   initialization has occurred.

The validator returns a success constant if both pass.

Security benefit:
The upgrade can be reverted when the resulting account
does not meet the validator's expected conditions.

Limitation:
These checks do not prove the absence of all storage
collisions, unexpected permissions, or stale state.
The validation guarantees depend on the supplied validator.

## 6. Storage and Redelegation

The proxy uses ERC-1967 implementation storage.

The repository README describes support for A -> B -> A
delegation patterns.

However, changing the implementation does not generally
mean that every old wallet storage slot has been erased.

The external nonce tracker is independent of the account's
ordinary storage, but other wallet state requires separate
analysis.

Status:
Source-level mechanisms identified.
Detailed A -> B -> A test coverage still needs review.

## 7. Comparison with Our Prototype

| Property | Our prototype | Coinbase proxy |
| --- | --- | --- |
| EIP-7702 support | Foundry Prague tests | EIP-7702 proxy |
| Implementation selection | Direct A/B redelegation | ERC-1967 proxy |
| Storage isolation | ERC-7201 experimental wallet | ERC-1967 implementation slot |
| Upgrade signatures | Simplified account-bound signatures | Structured transition-specific hash |
| Replay nonce | EOA storage slot 1 | External NonceTracker |
| Post-upgrade checks | Test assertions | Configurable state validator |
| Cleanup | Explicit local permission clearing | Implementation-specific; not universal |

## 8. Critical Analysis

Coinbase addresses several problems observed in our controlled
experiments, particularly local nonce corruption, unauthorized
implementation changes, and missing initialization.

Its architecture does not imply that arbitrary third-party wallet
implementations can safely share or migrate all account storage.

Important distinctions:

- ERC-1967 is not equivalent to ERC-7201.
- External nonce tracking does not eliminate stale permissions.
- The validator verifies selected invariants, not all storage.
- Proxy implementation changes differ from EIP-7702 redelegation.
- A successful audit does not prove the absence of every bug.

We have not identified an exploitable vulnerability in Coinbase.

## 9. Tests and Audits

Repository test directory: test/
Audit directory: audits/

Available audit reports:
- Cantina-February-2025.pdf
- Cantina-March-2025.pdf
- Cantina-Competition-April-2025.pdf

Pending:
- Identify tests covering nonce replay.
- Identify tests covering invalid initialization.
- Identify A -> B -> A test cases.
- Examine audit findings and their resolution status.
- Record what remains untested or uncertain.

Do not interpret missing tests as proof of a vulnerability.

## 10. Research Relevance

This implementation provides a real-world comparison for
our controlled EIP-7702 storage-collision experiments.

Main question:
How do storage isolation, external replay-protection state,
and post-upgrade validation interact during wallet migration?

The analysis is preliminary until tests and audits are reviewed.

## 11. Test Coverage Review

Reviewed at commit:
80a4cd29f2ec38764d733e61e9c99923eb3230e5

### Signature and Replay Protection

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

These tests exercise replay prevention, transition-specific
authorization, parameter binding, and signature expiry.

### External Nonce Tracking

Source: test/NonceTracker.t.sol

Relevant tests:
- test_nonces_initialNonceIsZero
- test_useNonce_incrementsNonce_afterVerification
- test_nonces_maintainsCorrectNonce_afterMultipleIncrements
- test_nonces_tracksNoncesIndependently_forDifferentAccounts

These tests check initialization, increments, and separation
between account nonce entries.

### State Validation and Implementation Changes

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

These tests exercise implementation transitions and specific
post-upgrade validation conditions.

The reviewed test excerpts do not establish comprehensive
A -> B -> A cleanup or arbitrary storage-migration safety.

Test names and inspected source provide evidence of intended
coverage. This review does not independently execute Coinbase's
full upstream test suite.

## 12. Historical Security Audit Review

Audits:
- Cantina-February-2025.pdf
- Cantina-March-2025.pdf
- Cantina-Competition-April-2025.pdf

These reports review historical revisions. Their findings
must not automatically be treated as present-day vulnerabilities.

### February 2025

Reviewed commit: 9c0c9e62

Reported:
- 1 high
- 3 medium
- 3 low
- 4 informational

Relevant findings:

HIGH: Reusable initialization signatures could force a wallet
back to an earlier implementation after migration.

Resolution: Coinbase added external nonce tracking.
Cantina marked the fix verified.

MEDIUM: A generic ERC-7201 initialization namespace could
conflict with another implementation using the same identifier.

Resolution: Coinbase removed the initialization flag.
Cantina marked this finding fixed.

LOW: Redelegation to another ERC-1967 proxy could reuse
old implementation-slot state and bypass proxy assumptions.

Resolution: Discussed mitigation through off-chain monitoring
and recovery. Important limitations remained acknowledged.

Other findings concerned ERC-1271 signature behavior,
receive-function compatibility, and signature formatting.

### March 2025

Reviewed commit: 358ab76f

Reported:
- 1 low
- 3 informational

LOW: The chosen validator might not enforce invariants
appropriate to the selected implementation.

Resolution: Implementation-specific validation and a
success magic value were added. Cantina marked it fixed.

INFORMATIONAL: Cross-chain signatures require compatible
nonce sequences, implementation histories, and addresses.

Resolution: Acknowledged. Cross-chain signing remained
available as an explicit option.

### April 2025 Competition

Competition: March 20-25, 2025
Report: April 13, 2025

Reported:
- 2 medium
- 2 low
- 5 informational

The report details the two medium findings.

MEDIUM: Chain-agnostic signatures assume that referenced
contracts at the same addresses are trustworthy across chains.

This can fail if addresses resolve to different code or
different trust assumptions on other chains.

The checked-out repository describes deterministic deployments,
but this does not establish universal cross-chain safety.

MEDIUM: Upgrade signatures had no expiration check in the
audited historical revision.

Current-source observation:
EIP7702Proxy.setImplementation() includes an expiry
parameter and reverts if block.timestamp >= expiry.

The expiry issue is therefore addressed in the examined source.

The competition report's low and informational findings
are counted here, but their details are not enumerated
in that report.

## 13. Comparison with Our Research Experiments

Experiment: A -> B -> A stale permissions
Audit connection: February high-severity initialization replay.

Experiment: ERC-7201 storage isolation
Audit connection: February generic-namespace collision concern.

Experiment: Nonce collision invalidates cleanup signature
Audit connection: Coinbase's external NonceTracker mitigation.

Experiment: Authenticated initialization
Audit connection: Signature binding, expiry, and replay tests.

Experiment: Different implementation storage layouts
Audit connection: Redelegation into another ERC-1967 proxy.

These are related mechanisms, not identical attack traces.

## 14. Preliminary Research Conclusions

1. Storage persistence creates risks beyond direct slot
   collisions, including initialization replay and stale state.

2. ERC-7201 reduces accidental layout collisions when
   namespaces are chosen and implemented correctly.

3. External replay-protection storage can isolate upgrade
   nonces from arbitrary mutations to EOA-local storage.

4. Post-upgrade validation is useful but only enforces
   the checks implemented by the selected validator.

5. Signature-based implementation transitions need
   context binding, replay protection, and appropriate expiry.

6. Compatibility between different wallet implementations
   cannot be inferred from either ERC-1967 or ERC-7201 alone.

7. Our experiments reproduce selected failure mechanisms,
   not previously undisclosed Coinbase vulnerabilities.

## 15. Remaining Questions

- What happens to implementation-specific permission mappings
  after a genuine EIP-7702 A -> B -> A redelegation?

- Can cleanup mechanisms leave stale access-control state?

- Which wallet implementations expose ERC-7779-style
  migration hooks or historical storage-base information?

- How frequently does redelegation between distinct
  implementations actually occur on-chain?

- Which protections depend on off-chain wallet software?

These questions will guide subsequent case studies.

