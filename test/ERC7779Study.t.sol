// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../src/ERC7779StudyWallet.sol";
import "../src/WalletB.sol";

contract ERC7779StudyTest is Test {
    uint256 aliceKey = 0xA11CE;
    address alice;
    address bob = address(0xB0B);
    address charlie = address(0xC0FFEE);

    bytes32 constant BASE_A = keccak256("erc7779.study.wallet.a");
    bytes32 constant BASE_B = keccak256("erc7779.study.wallet.b");

    ERC7779StudyWallet walletA;
    ERC7779StudyWallet walletB;
    ERC7779UnsafeCleanupWallet unsafeWallet;
    WalletB legacyWallet;

    function setUp() public {
        alice = vm.addr(aliceKey);
        walletA = new ERC7779StudyWallet(BASE_A);
        walletB = new ERC7779StudyWallet(BASE_B);
        unsafeWallet = new ERC7779UnsafeCleanupWallet(BASE_A);
        legacyWallet = new WalletB();
    }

    function _delegate(address implementation) internal {
        Vm.SignedDelegation memory delegation = vm.signDelegation(implementation, aliceKey);
        vm.attachDelegation(delegation);
    }

    function _signature(address newSigner, uint256 nonceValue, bytes32 base)
        internal
        returns (uint8 v, bytes32 r, bytes32 s)
    {
        bytes32 digest = keccak256(
            abi.encode(
                "ERC7779StudyWallet:initialize",
                block.chainid,
                alice,
                base,
                newSigner,
                nonceValue
            )
        );
        return vm.sign(aliceKey, digest);
    }

    function _initialize(address newSigner, bytes32 base) internal {
        uint256 nextNonce = ERC7779StudyWallet(alice).nonce();
        (uint8 v, bytes32 r, bytes32 s) = _signature(newSigner, nextNonce, base);
        ERC7779StudyWallet(alice).initialize(newSigner, v, r, s);
    }

    // the check is an application migration policy, not automatic ERC-7779 enforcement.
    function _canUseBase(bytes32 proposedBase) internal view returns (bool) {
        (bool ok, bytes memory data) = alice.staticcall(
            abi.encodeWithSelector(IStudyInteroperableAccount.accountStorageBases.selector)
        );
        if (!ok || data.length < 64) return false;
        bytes32[] memory bases = abi.decode(data, (bytes32[]));
        for (uint256 i = 0; i < bases.length; i++) {
            if (bases[i] == proposedBase) return false;
        }
        return true;
    }

    function testStorageBaseHistoryAcrossRedelegation() public {
        _delegate(address(walletA));
        _initialize(bob, BASE_A);

        bytes32[] memory first = ERC7779StudyWallet(alice).accountStorageBases();
        assertEq(first.length, 1);
        assertEq(first[0], BASE_A);
        assertFalse(_canUseBase(BASE_A));
        assertTrue(_canUseBase(BASE_B));

        _delegate(address(walletB));
        _initialize(charlie, BASE_B);
        bytes32[] memory second = ERC7779StudyWallet(alice).accountStorageBases();
        assertEq(second.length, 2);
        assertEq(second[0], BASE_A);
        assertEq(second[1], BASE_B);

        _delegate(address(walletA));
        bytes32[] memory restored = ERC7779StudyWallet(alice).accountStorageBases();
        assertEq(restored.length, 2);
        assertEq(restored[0], BASE_A);
        assertEq(restored[1], BASE_B);
        assertFalse(_canUseBase(BASE_A));
        assertFalse(_canUseBase(BASE_B));
    }

    function testMissingLegacyInterfaceFailsClosed() public {
        assertEq(alice.code.length, 0);

        _delegate(address(legacyWallet));
        assertEq(alice.code, abi.encodePacked(hex"ef0100", address(legacyWallet)));

        // a known wallet b getter works, but the ERC-7779 interface is absent.
        assertEq(WalletB(alice).admin(), address(0));
        (bool ok, bytes memory result) = alice.staticcall(
            abi.encodeWithSelector(IStudyInteroperableAccount.accountStorageBases.selector)
        );
        assertTrue(!ok || result.length == 0);
        assertFalse(_canUseBase(BASE_A));
    }

    function testSafeCleanupPreservesNonceAndBlocksReplay() public {
        _delegate(address(walletA));
        (uint8 v, bytes32 r, bytes32 s) = _signature(bob, 0, BASE_A);
        ERC7779StudyWallet(alice).initialize(bob, v, r, s);
        assertEq(ERC7779StudyWallet(alice).nonce(), 1);

        vm.prank(alice);
        ERC7779StudyWallet(alice).onRedelegation();
        assertEq(ERC7779StudyWallet(alice).signer(), address(0));
        assertEq(ERC7779StudyWallet(alice).nonce(), 1);

        _delegate(address(legacyWallet));
        _delegate(address(walletA));
        vm.expectRevert("Invalid signature");
        ERC7779StudyWallet(alice).initialize(bob, v, r, s);
        assertEq(ERC7779StudyWallet(alice).signer(), address(0));
    }

    function testUnsafeCleanupResetsNonceAndAllowsReplay() public {
        _delegate(address(unsafeWallet));
        (uint8 v, bytes32 r, bytes32 s) = _signature(bob, 0, BASE_A);
        ERC7779StudyWallet(alice).initialize(bob, v, r, s);
        assertEq(ERC7779StudyWallet(alice).nonce(), 1);

        vm.prank(alice);
        ERC7779UnsafeCleanupWallet(alice).onRedelegation();
        assertEq(ERC7779StudyWallet(alice).nonce(), 0);

        _delegate(address(legacyWallet));
        _delegate(address(unsafeWallet));
        ERC7779StudyWallet(alice).initialize(bob, v, r, s);
        assertEq(ERC7779StudyWallet(alice).signer(), bob);
    }

    function testUnauthorizedCleanupOrReinitializationFails() public {
        _delegate(address(walletA));
        _initialize(bob, BASE_A);

        vm.prank(charlie);
        vm.expectRevert("Not account owner");
        ERC7779StudyWallet(alice).onRedelegation();

        vm.prank(alice);
        ERC7779StudyWallet(alice).onRedelegation();

        bytes32 digest = keccak256(
            abi.encode(
                "ERC7779StudyWallet:initialize",
                block.chainid,
                alice,
                BASE_A,
                charlie,
                uint256(1)
            )
        );
        uint256 outsiderKey = 0xC0FFEE;
        assertTrue(vm.addr(outsiderKey) != alice);
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(outsiderKey, digest);
        vm.expectRevert("Invalid signature");
        ERC7779StudyWallet(alice).initialize(charlie, v, r, s);
    }
}
