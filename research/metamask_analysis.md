# Case Study 2: MetaMask Delegation Framework

## 1. Source information

- Repository: https://github.com/MetaMask/delegation-framework
- Release: v1.3.0
- Commit: bfbdf9795a976833ed2fa000baf42fbb83958b03
- Primary contracts:
  - EIP7702StatelessDeleGator
  - EIP7702DeleGatorCore
  - DelegationManager
  - NonceEnforcer
- Scope: I looked at storage isolation, authorization persistence, replay protection,
  revocation and redelegation.

## 2. Account architecture

Coinbase uses an ERC-1967 proxy. MetaMask does it differently and provides a stateless
EIP-7702 delegation implementation. The account delegates directly to
EIP7702StatelessDeleGator.

The primary signer is the EOA itself, not an owner address stored in the EOA's contract
storage.

Source: src/EIP7702/EIP7702StatelessDeleGator.sol

Signature validation compares the recovered signer against `address(this)`. The
stateless implementation doesn't need a separate account initialization step.

Security benefit: old owner addresses sitting in EOA storage can't directly decide who
the primary signer is for this implementation.

Limitation: a stateless implementation doesn't mean the whole authorization system is
stateless.

## 3. Access control

Source: src/EIP7702/EIP7702DeleGatorCore.sol, lines 106-163

The core defines three authorization boundaries I care about:

- onlyEntryPoint
- onlyEntryPointOrSelf
- onlyDelegationManager

The EntryPoint and DelegationManager addresses are immutable implementation
parameters.

The constructor limits the length of the EIP712 name and version so that long strings
don't end up in storage. Child implementations that add state are advised to use
namespaced storage.

## 4. External UserOperation nonces

Source: src/EIP7702/EIP7702DeleGatorCore.sol, lines 420-432

`getNonce()` reads the account's nonce from the EntryPoint. The nonce is tied to the
account address and a nonce key.

Security benefit: EOA-local storage collisions can't directly overwrite the EntryPoint's
nonce storage.

Limitation: different EntryPoint contracts can keep independent nonce histories, so
signatures have to bind the right context.

This is different from Coinbase's NonceTracker, which protects the proxy's
implementation-change authorizations.

## 5. External permission revocation

Source: src/DelegationManager.sol, lines 43-44, 90-108, 183-203

The DelegationManager keeps:

    mapping(bytes32 delegationHash => bool isDisabled)
        public disabledDelegations;

The delegator can disable or enable individual delegations. When a delegation is
redeemed, disabled delegation hashes get rejected.

Because this mapping sits in a separate contract, changing the EIP-7702 delegation
target doesn't directly erase the revocation state.

Limitation: this protection assumes the account keeps using the same DelegationManager
and compatible authorization mechanisms.

## 6. Nonce-based permission revocation

Source: src/enforcers/NonceEnforcer.sol

The NonceEnforcer keeps a nested mapping indexed by DelegationManager address and
delegator address. Its `beforeHook` checks that the signed nonce matches the nonce
currently stored. The delegator can increment the nonce to invalidate permissions tied
to an earlier nonce.

Important: NonceEnforcer is an optional caveat. It is separate from EntryPoint
UserOperation nonces and from revoking an individual delegation. Permissions without
this caveat don't automatically get its nonce-based invalidation.

## 7. Delegation hash and permission persistence

Source: src/libraries/EncoderLib.sol, lines 18-28, 50-53

The delegation hash includes:

- the delegation type hash
- the delegate
- the delegator
- the authority
- the caveat hashes
- a salt

The caveat hash binds the enforcer address and terms. The EIP712 domain also binds the
signature to its DelegationManager and chain context.

The delegation hash does not explicitly include the current EIP-7702 implementation
address or a redelegation epoch.

My hypothesis: a permission that was signed earlier and never revoked may still work
after the account returns to the same compatible implementation. Whether it does
depends on the manager, the signature validation, the authority chain, the caveats and
execution compatibility.

I have not tested this hypothesis against MetaMask in this project.

Permissions that persist on purpose are not necessarily a vulnerability.

## 8. Upstream test coverage

### EIP-7702 authorization

Source: test/EIP7702StatelessDeleGatorTest.t.sol

Relevant tests:
- test_allow_invokeOffchainDelegation
- test_allow_signatureFromEOA
- test_notAllow_invalidSignatureFromInvalidEOA
- test_notAllow_invalidSignatureLength

These cover redeeming a signed delegation and validating signatures that come from the
EOA.

### Revocation

Source: test/RevokeDelegationMidChainTest.t.sol
Test: test_delegationChain_RevocationMidChain

The test builds a delegation chain with different account types, including an EIP-7702
account. An intermediate permission gets disabled, and after that the counter stops
increasing. The test checks for a UserOperation revert event and an unchanged counter.
It doesn't decode the exact revert reason.

### Storage migration

Source: test/ProxyMigrationTest.t.sol

Relevant tests:
- test_upgradeMultipleTimes
- test_upgradeWithoutStorageCleanup

The first test switches MultiSig -> Hybrid -> MultiSig and checks that the previous
implementation's storage gets cleaned up. The second one deliberately keeps the storage
and checks that the previous MultiSig owner array stays populated.

These are ordinary UUPS proxy upgrades, not protocol-level EIP-7702 redelegation
experiments.

I read these tests but didn't run them myself.

## 9. Historical security audit findings

I screened the nine audit reports that exist at the v1.3.0 commit (I listed them with
`git ls-tree` at the pinned commit). Newer reports on the main branch are not part of
this release, so I left them out.

### Cyfrin March 2025

- File: audits/cyfrin/cyfrin-3-25.pdf
- Report date: March 18, 2025
- Reviewed commit: d522a38b0b0f...
- Finding: H-1, section 7.1.1
- Severity: High
- PDF pages: 8-10

The older UserOperation hashing logic left out the EntryPoint address. If the account
switched to an implementation with a different EntryPoint, a UserOperation that had
already been executed could be replayed. The report includes an EIP-7702
implementation-change proof of concept that uses `vm.etch`.

Resolution: EntryPoint binding was added in commit 1f91637. Cyfrin marked the finding
resolved.

Why it matters for my project: external nonce storage isn't enough when the signed
operations aren't bound to the right context.

In v1.3.0, `getPackedUserOperationHash()` encodes the EntryPoint address (checked in
section 14).

### Diligence February 2025

- File: audits/diligence/diligence-2-25.pdf
- Reviewed commit: d522a38b0b0f1c27d896790262302a52c3720e06

Section 3.1 describes the EIP-7702 architecture.

- Finding: Section 5.1
- Severity: Critical
- Status: partially addressed in the report

NativeTokenStreamingEnforcer didn't restrict execution targets and calldata on its own.
The recommended fix was to combine it with additional caveats.

Why it matters for my project: authorization safety depends on how the permission
restrictions are composed. This is not a storage-collision vulnerability.

### Diligence June 2024

- File: audits/diligence/diligence-6-24.pdf
- Reviewed commit: ee9f363e1128c7ef214f36e08dc0ce0b1069ef26
- Finding: Section 5.11
- Severity: Minor
- PDF page: 10

The auditors discussed how proxy upgrades that keep storage could interact with signer
reinitialization. The finding was a precaution for future versions. The report is from
before EIP-7702 support, and it says the proposed fixes were not reviewed.

### Additional audit screening

- cyfrin-4-25.pdf: streaming enforcers raising spend without a real transfer, swap
  adapter payload inconsistencies, unlimited-spend delegations and fee-on-transfer
  tokens.
- cyfrin-5-25-part1.pdf: missing zero-address checks and ambiguous expiration timestamp
  validation in the swap adapter.
- cyfrin-5-25-part2.pdf: execution mode restriction and delegate-controlled privilege
  escalation in the logical OR caveat.
- diligence-4-25.pdf: missing safe transfer, slippage protection, `abi.encodePacked`,
  input validation and deadline enforcement.
- diligence-8-24.pdf: open delegations with the payment enforcer, front-running and
  differences from the ERC-7579 draft.
- diligence-9-24.pdf: misuse of the ERC1155 and ERC721 balance enforcers and calldata
  length. Internally dated October 2024.

These reports give broader context on authorization security, but they aren't direct
evidence of stale permissions after an EIP-7702 redelegation.

I kept the severity labels exactly as each auditor reported them.

## 10. ERC-7779 interoperability

I ran a text search of src/ and documents/ for `7779`, `onRedelegation`,
`accountStorageBases` and `accountId` and found no ERC-7779 names. The one `accountIds`
hit is in `documents/PartialERC7579.md`, which lists it as an unsupported ERC-7579
feature, so it is a different standard. That is preliminary negative evidence. It isn't
proof that no migration mechanism exists.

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

The two nonce mechanisms protect different kinds of authorization, so they shouldn't be
treated as interchangeable.

## 12. Conclusions

1. Stateless account implementations avoid some forms of local owner-storage confusion.
2. External authorization state reduces exposure to direct EOA-local storage
   collisions.
3. External state doesn't automatically invalidate old permissions when an account
   changes its delegation target.
4. Replay protection needs proper signature context binding as well as nonce tracking.
5. Explicit revocation and correctly composed caveats matter for managing the life of a
   permission.
6. Ordinary proxy migration tests can't replace direct EIP-7702 redelegation tests.
7. Historical audit findings shouldn't be presented as new vulnerabilities in the
   release I examined.

## 13. Limitations

- This is a review of the code, docs and audit reports of one pinned release (v1.3.0).
  I did not run the wallet.
- I didn't run the upstream test suite.
- I didn't run a MetaMask A -> B -> A permission test.
- I haven't verified that this source revision matches the deployed runtime bytecode.
- I haven't found a new MetaMask vulnerability.
- How often redelegation happens on-chain is still unmeasured here. My 300-block pilot
  is only a small sample.

## 14. Verification of the historical replay fix

Verified in v1.3.0.

Source: src/EIP7702/EIP7702DeleGatorCore.sol, lines 462-495

`getPackedUserOperationHash()` includes both the UserOperation nonce and the EntryPoint
address.

Fix commit: 1f91637e7f61d03e012b7c9d7fc5ee4dc86ce3f3
Date: March 7, 2025

The commit says it addresses audit finding 7.1.1 and adds regression test code.

I confirmed the mitigation by reading the source. I didn't run the upstream regression
tests.
