// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";

import "../src/WalletA.sol";
import "../src/WalletB.sol";
import "../src/WalletACleanup.sol";
import "../src/WalletB7201.sol";

contract ImprovementsTest is Test {
    uint256 aliceKey = 0xA11CE;

    address alice;
    address bob = address(0xB0B);
    address charlie = address(0xC0FFEE);

    WalletA walletA;
    WalletB walletB;
    WalletACleanup cleanupWallet;
    WalletB7201 wallet7201;

    function setUp() public {
        alice = vm.addr(aliceKey);

        walletA = new WalletA();
        walletB = new WalletB();
        cleanupWallet = new WalletACleanup();
        wallet7201 = new WalletB7201();
    }

    function delegateTo(address implementation) internal {
        Vm.SignedDelegation memory delegation = vm.signDelegation(implementation, aliceKey);

        vm.attachDelegation(delegation);
    }

    function initializeA() internal {
        bytes32 message = keccak256(abi.encode("WalletA:initialize", block.chainid, alice, bob));

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletA(alice).initialize(bob, v, r, s);
    }

    function initializeCleanupWallet() internal {
        uint256 currentNonce = WalletACleanup(alice).nonce();

        bytes32 message = keccak256(
            abi.encode("WalletACleanup:initialize", block.chainid, alice, bob, currentNonce)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletACleanup(alice).initialize(bob, v, r, s);
    }

    function testERC7201StorageIsolation() public {
        delegateTo(address(walletA));
        initializeA();

        // bob is stored in slot 0.
        bytes32 slot0 = vm.load(alice, bytes32(uint256(0)));
        assertEq(slot0, bytes32(uint256(uint160(bob))));

        // redelegate to the erc-7201 wallet.
        delegateTo(address(wallet7201));

        // bob must not inherit administrator access.
        assertEq(WalletB7201(alice).admin(), address(0));

        vm.prank(bob);
        vm.expectRevert("Not admin");
        WalletB7201(alice).adminAction();

        // alice explicitly appoints charlie.
        bytes32 message = keccak256(
            abi.encode("WalletB7201:initialize", block.chainid, alice, charlie)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletB7201(alice).initializeAdmin(charlie, v, r, s);

        // charlie can perform the same state-changing
        // administrative action used in the vulnerable wallet.
        vm.prank(charlie);
        WalletB7201(alice).adminAction();

        assertEq(WalletB7201(alice).admin(), charlie);
        assertEq(WalletB7201(alice).adminActions(), 1);

        // bob's original storage remains untouched.
        assertEq(vm.load(alice, bytes32(uint256(0))), slot0);

        // inspect the actual erc-7201 storage root.
        bytes32 root = WalletB7201(alice).storageLocation();

        assertTrue(root != bytes32(0));
        assertEq(uint256(root) & 0xff, 0);

        assertEq(address(uint160(uint256(vm.load(alice, root)))), charlie);
    }

    function testNonceCollisionInvalidatesCleanup() public {
        // start with the cleanup-capable wallet.
        delegateTo(address(cleanupWallet));
        initializeCleanupWallet();

        assertEq(WalletACleanup(alice).nonce(), 1);

        // alice signs cleanup using nonce 1.
        bytes32 oldMessage = keccak256(
            abi.encode("WalletACleanup:cleanup", block.chainid, alice, uint256(1))
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, oldMessage);

        // redelegate to the vulnerable wallet b.
        delegateTo(address(walletB));

        // bob is interpreted as admin from slot 0.
        assertEq(WalletB(alice).admin(), bob);

        // wallet b interprets slot 1 as adminactions.
        assertEq(WalletB(alice).adminActions(), 1);

        vm.prank(bob);
        WalletB(alice).adminAction();

        // wallet b has now changed slot 1 to 2.
        assertEq(WalletB(alice).adminActions(), 2);

        // return to the cleanup wallet.
        delegateTo(address(cleanupWallet));

        // the cleanup wallet reads the same slot as its nonce.
        assertEq(WalletACleanup(alice).nonce(), 2);

        // alice's previously signed cleanup is invalid.
        vm.expectRevert("Invalid signature");
        WalletACleanup(alice).cleanup(v, r, s);

        // bob's permission is still active.
        assertEq(WalletACleanup(alice).authorizedSigner(), bob);

        // a fresh signature using nonce 2 succeeds.
        bytes32 newMessage = keccak256(
            abi.encode("WalletACleanup:cleanup", block.chainid, alice, uint256(2))
        );

        (v, r, s) = vm.sign(aliceKey, newMessage);

        WalletACleanup(alice).cleanup(v, r, s);

        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        assertEq(WalletACleanup(alice).nonce(), 3);
    }

    function testUnauthorizedCleanupFails() public {
        delegateTo(address(cleanupWallet));
        initializeCleanupWallet();

        bytes32 message = keccak256(
            abi.encode("WalletACleanup:cleanup", block.chainid, alice, uint256(1))
        );

        // sign with a key that does not belong to alice.
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(0xB0B, message);

        vm.expectRevert("Invalid signature");
        WalletACleanup(alice).cleanup(v, r, s);

        assertEq(WalletACleanup(alice).authorizedSigner(), bob);
        assertEq(WalletACleanup(alice).nonce(), 1);
    }

    function testUnauthorizedERC7201InitializationFails() public {
        delegateTo(address(wallet7201));

        bytes32 message = keccak256(
            abi.encode("WalletB7201:initialize", block.chainid, alice, charlie)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(0xB0B, message);

        vm.expectRevert("Invalid signature");
        WalletB7201(alice).initializeAdmin(charlie, v, r, s);

        assertEq(WalletB7201(alice).admin(), address(0));
    }

    function testDelegationDesignators() public {
        delegateTo(address(walletA));

        // the eoa's code points to wallet a.
        assertEq(alice.code, abi.encodePacked(hex"ef0100", address(walletA)));

        delegateTo(address(walletB));

        // the eoa's code now points to wallet b.
        assertEq(alice.code, abi.encodePacked(hex"ef0100", address(walletB)));

        delegateTo(address(wallet7201));

        // finally it points to the erc-7201 wallet.
        assertEq(alice.code, abi.encodePacked(hex"ef0100", address(wallet7201)));
    }
}
