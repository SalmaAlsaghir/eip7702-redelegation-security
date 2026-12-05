# Case Study 2: MetaMask Delegation Framework

## 1. Source Information

Repository: https://github.com/MetaMask/delegation-framework

Release: v1.3.0

Commit:
bfbdf9795a976833ed2fa000baf42fbb83958b03

Primary contracts:
- EIP7702StatelessDeleGator
- EIP7702DeleGatorCore
- DelegationManager
- NonceEnforcer

Scope: Storage isolation, authorization persistence,
replay protection, revocation, and redelegation.

## 2. Account Architecture

Unlike Coinbase's ERC-1967 proxy architecture, MetaMask
provides a stateless EIP-7702 delegation implementation.

The account delegates directly to EIP7702StatelessDeleGator.

The primary signer is the EOA itself, rather than an owner
address stored in the EOA's contract storage.

Source:
src/EIP7702/EIP7702StatelessDeleGator.sol

Signature validation compares the recovered signer against
address(this).

The stateless implementation does not require separate
account initialization.

Security benefit:
Old owner addresses in EOA storage cannot directly determine
the primary signer of this implementation.

Limitation:
Stateless execution does not imply that the complete
authorization system is stateless.

## 3. Access Control

Source:
src/EIP7702/EIP7702DeleGatorCore.sol, lines 106-163

The core defines three relevant authorization boundaries:

- onlyEntryPoint
- onlyEntryPointOrSelf
- onlyDelegationManager

The EntryPoint and DelegationManager addresses are immutable
implementation parameters.

The constructor restricts EIP712 name and version lengths
to avoid using storage for long strings.

Child implementations introducing state are advised to use
namespaced storage.

## 4. External UserOperation Nonces

Source:
src/EIP7702/EIP7702DeleGatorCore.sol, lines 420-432

getNonce() retrieves the account's nonce from the EntryPoint.

The nonce is associated with the account address and nonce key.

Security benefit:
EOA-local storage collisions do not directly overwrite
the EntryPoint's nonce storage.

Limitation:
Different EntryPoint contracts may maintain independent nonce
histories. Signatures must therefore bind the correct context.

This differs from Coinbase's NonceTracker, which protects
proxy implementation-change authorizations.

## 5. External Permission Revocation

Source:
src/DelegationManager.sol, lines 43-44, 90-108, 183-203

The DelegationManager maintains:

mapping(bytes32 delegationHash => bool isDisabled)
    public disabledDelegations;

The delegator can disable or enable individual delegations.

During redemption, disabled delegation hashes are rejected.

Because this mapping is stored in a separate contract,
changing an EIP-7702 delegation target does not directly
erase revocation state.

Limitation:
This protection assumes continued use of the relevant
DelegationManager and compatible authorization mechanisms.

## 6. Nonce-Based Permission Revocation

Source:
src/enforcers/NonceEnforcer.sol

The NonceEnforcer maintains a nested mapping indexed by
DelegationManager address and delegator address.

Its beforeHook verifies that the signed nonce matches
the currently stored nonce.

The delegator can increment the nonce to invalidate
permissions associated with an earlier nonce.

Important:
NonceEnforcer is an optional caveat.

It is distinct from EntryPoint UserOperation nonces
and individual delegation revocation.

Permissions without this caveat do not automatically
receive its nonce-based invalidation guarantees.

## 7. Delegation Hash and Permission Persistence

Source:
src/libraries/EncoderLib.sol, lines 18-28, 50-53

The delegation hash includes:

- Delegation type hash
- Delegate
- Delegator
- Authority
- Caveat hashes
- Salt

The caveat hash binds the enforcer address and terms.

The EIP712 domain further binds the signature to its
DelegationManager and chain context.

The delegation hash does not explicitly include the current
EIP-7702 implementation address or a redelegation epoch.

Research hypothesis:
A previously signed, unrevoked permission may remain usable
after returning to the same compatible implementation.

This depends on the manager, signature validation,
authority chain, caveats, and execution compatibility.

This hypothesis has not been experimentally verified
against MetaMask in this project.

Intentional permission persistence is not necessarily
a security vulnerability.

## 8. Upstream Test Coverage

### EIP-7702 Authorization

Source:
test/EIP7702StatelessDeleGatorTest.t.sol

Relevant tests:
- test_allow_invokeOffchainDelegation
- test_allow_signatureFromEOA
- test_notAllow_invalidSignatureFromInvalidEOA
- test_notAllow_invalidSignatureLength

These tests exercise signed delegation redemption and
EOA-based signature validation.

### Revocation

Source:
test/RevokeDelegationMidChainTest.t.sol

Test:
test_delegationChain_RevocationMidChain

The test constructs a mixed-account delegation chain
including an EIP-7702 account.

An intermediate permission is disabled, after which
the counter no longer increases.

The test checks a UserOperation revert event and unchanged
counter, rather than decoding the exact revert reason.

### Storage Migration

Source:
test/ProxyMigrationTest.t.sol

Relevant tests:
- test_upgradeMultipleTimes
- test_upgradeWithoutStorageCleanup

The first test switches MultiSig -> Hybrid -> MultiSig
and checks cleanup of previous implementation storage.

The second deliberately retains storage and verifies
that the previous MultiSig owner array remains populated.

These are conventional UUPS proxy upgrades, not protocol-level
EIP-7702 redelegation experiments.

The upstream tests were inspected but not independently
executed as part of this project.

## 9. Historical Security Audit Findings

Nine repository audit reports were screened for relevance.

### Cyfrin March 2025

File: audits/cyfrin/cyfrin-3-25.pdf
Report date: March 18, 2025
Reviewed commit: d522a38b0b0f...
Finding: H-1, section 7.1.1
Severity: High
PDF pages: 8-10

The historical UserOperation hashing logic omitted
the EntryPoint address.

Changing to an implementation with a different EntryPoint
could allow replay of a previously executed UserOperation.

The report includes an EIP-7702 implementation-change
proof of concept using vm.etch.

Resolution:
EntryPoint binding was added in commit 1f91637.
Cyfrin marked the finding resolved.

Research relevance:
External nonce storage is insufficient when signed
operations are not bound to the corresponding context.

The inspected v1.3.0 type hash includes EntryPoint.
The complete hash construction should also be checked.

### Diligence February 2025

File: audits/diligence/diligence-2-25.pdf
Reviewed commit:
d522a38b0b0f1c27d896790262302a52c3720e06

Section 3.1 describes the EIP-7702 architecture.

Finding: Section 5.1
Severity: Critical
Status: Partially addressed in the report

NativeTokenStreamingEnforcer did not independently
restrict execution targets and calldata.

The recommended mitigation involved composing it with
additional caveats.

Research relevance:
Authorization safety depends on the composition of
permission restrictions.

This is not itself a storage-collision vulnerability.

### Diligence June 2024

File: audits/diligence/diligence-6-24.pdf
Reviewed commit:
ee9f363e1128c7ef214f36e08dc0ce0b1069ef26

Finding: Section 5.11
Severity: Minor
PDF page: 10

The auditors discussed compatibility between storage-retaining
proxy upgrades and signer reinitialization behavior.

The finding was a precaution concerning future versions.

The report predates EIP-7702 support and explicitly states
that proposed fixes were not reviewed.

### Additional Audit Screening

cyfrin-4-25.pdf:
Allowance accounting and execution-mode restrictions.

cyfrin-5-25-part1.pdf:
Swap adapter validation and signature expiration.

cyfrin-5-25-part2.pdf:
Logical OR caveat composition and permission boundaries.

diligence-4-25.pdf:
Periodic allowances, swap authorization, and execution checks.

diligence-8-24.pdf:
Delegation redemption, payment enforcers, and front-running.

diligence-9-24.pdf:
Caveat enforcement and cryptographic changes.
Internally dated October 2024.

These additional reports provide broader authorization
security context but are not direct evidence of stale
permissions after EIP-7702 redelegation.

Audit severity classifications are preserved as reported
by their respective auditors.

## 10. ERC-7779 Interoperability

A text search of src/ and documents/ returned no matches
for the queried ERC-7779 interface names.

This is preliminary negative search evidence, not a
comprehensive proof that no migration mechanism exists.

## 11. Comparison with Coinbase

| Property | Coinbase | MetaMask |
| --- | --- | --- |
| Architecture | ERC-1967 proxy | Stateless EIP-7702 delegate |
| Owner storage | Wallet-dependent | No stored primary owner |
| Initialization | Signed upgrade and initialization | No separate initialization |
| External nonce state | NonceTracker | EntryPoint and optional NonceEnforcer |
| Permission revocation | Implementation-dependent | DelegationManager |
| Historical replay issue | Initialization replay | Cross-EntryPoint replay |
| Mitigation | External upgrade nonce | EntryPoint signature binding |

The nonce mechanisms protect different types of authorization
and should not be treated as interchangeable.

## 12. Research Conclusions

1. Stateless account implementations avoid some forms of
   local owner-storage confusion.

2. External authorization state reduces exposure to direct
   EOA-local storage collisions.

3. External state does not automatically invalidate old
   permissions when an account changes delegation target.

4. Replay protection requires appropriate signature context
   binding in addition to nonce tracking.

5. Explicit revocation and correctly composed caveats are
   important for permission lifecycle management.

6. Conventional proxy migration tests cannot substitute for
   direct EIP-7702 redelegation tests.

7. Historical audit findings must not be presented as
   newly discovered vulnerabilities in the examined release.

## 13. Limitations

- Source-level case study of a pinned release.
- No independent execution of the upstream test suite.
- No experimental MetaMask A -> B -> A permission test.
- No verified correspondence between this source revision
  and deployed runtime bytecode yet.
- No newly discovered MetaMask vulnerability established.
- On-chain redelegation frequency remains to be measured.


## 14. Verification of Historical Replay Fix

Verified in v1.3.0:

Source:
src/EIP7702/EIP7702DeleGatorCore.sol, lines 462-495

getPackedUserOperationHash() includes both the UserOperation
nonce and the EntryPoint address.

Fix commit:
1f91637e7f61d03e012b7c9d7fc5ee4dc86ce3f3

Date: March 7, 2025

The commit explicitly addresses audit finding 7.1.1
and adds regression test code.

The mitigation is confirmed through source inspection.
The upstream regression tests were not independently run.

