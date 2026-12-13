# References

This is the list of sources I used. For the two wallet case studies I pinned an exact
commit, and the audit reports are the ones that exist at that commit.

## Protocol and standards

1. V. Buterin, S. Wilson, A. Dietrichs and lightclient, "EIP-7702: Set Code for EOAs,"
   Ethereum Improvement Proposals, no. 7702. https://eips.ethereum.org/EIPS/eip-7702
2. "ERC-7779: Interoperable Delegated Accounts," draft ERC.
   https://eips.ethereum.org/EIPS/eip-7779
3. "ERC-7201: Namespaced Storage Layout," ERC. https://eips.ethereum.org/EIPS/eip-7201
4. Foundry, "signDelegation," Cheatcode Reference.
   https://getfoundry.sh/reference/cheatcodes/sign-delegation

## Prior research (from my proposal)

5. M. Huang, H. Liu, S. Yang, D. Wu and S. Wang, "Revealing the Dark Side of Smart
   Accounts: An Empirical Study of EIP-7702 Incurred Risks in Blockchain Ecosystem,"
   USENIX Security 2026, pp. 1887-1905.
   https://www.usenix.org/conference/usenixsecurity26/presentation/huang-mingyuan
6. R. Qian, Y. Cheng, L. Gao, Y. Zhang and Z. Guo, "DelegProof: A Machine-Checked
   Security Analysis of EIP-7702 Delegation," Cryptology ePrint Archive, 2026/2060.
   https://eprint.iacr.org/2026/2060

## Wallet implementations (pinned)

7. Base, `eip-7702-proxy`, commit `80a4cd29f2ec38764d733e61e9c99923eb3230e5`
   (2026-07-14). https://github.com/base/eip-7702-proxy
8. MetaMask, `delegation-framework`, v1.3.0, commit
   `bfbdf9795a976833ed2fa000baf42fbb83958b03` (2025-07-21).
   https://github.com/MetaMask/delegation-framework

## Audit reports

These are in the `audits/` folder of each repository at the pinned commit. They review
older revisions, so I don't treat their findings as current vulnerabilities.

Coinbase (Cantina):

- Cantina Managed review, February 2025 (review February 4 to 5, report dated April 25,
  2025), commit `9c0c9e62`.
- Cantina Managed review, March 2025 (review March 6 to 7, report dated March 11,
  2025), commit `358ab76f`.
- Cantina competition report, April 2025 (competition March 20 to 25, report dated
  April 13, 2025).

MetaMask (Cyfrin and Diligence):

- Cyfrin, `cyfrin-3-25` (March 18, 2025), `cyfrin-4-25` (April 1, 2025),
  `cyfrin-5-25-part1` (May 1, 2025), `cyfrin-5-25-part2` (May 7, 2025).
- Diligence, `diligence-6-24`, `diligence-8-24`, `diligence-9-24` (October 2024),
  `diligence-2-25`, `diligence-4-25`.

## Data

- Ethereum mainnet blocks 25,604,639 to 25,604,938 (July 24, 2026), collected with the
  scripts in `script/`. See `docs/reproducibility.md`.
