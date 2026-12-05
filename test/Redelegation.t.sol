// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../src/WalletA.sol";
import "../src/WalletB.sol";
import "../src/WalletBNamespace.sol";
import "../src/WalletACleanup.sol";

contract RedelegationTest is Test {
    WalletA walletA;
    WalletB walletB;
    WalletACleanup cleanupWallet;

    uint256 aliceKey = 0xA11CE;
    address alice;
    address bob = address(0xB0B);

    function setUp() public {
        alice = vm.addr(aliceKey);

        walletA = new WalletA();
        walletB = new WalletB();
        cleanupWallet = new WalletACleanup();
    }

    function delegateTo(address implementation) internal {
        Vm.SignedDelegation memory delegation = vm.signDelegation(implementation, aliceKey);

        vm.attachDelegation(delegation);
    }

    function initializeWalletA() internal {
        bytes32 message = keccak256(abi.encode("WalletA:initialize", block.chainid, alice, bob));

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletA(alice).initialize(bob, v, r, s);
    }

    function initializeCleanupWallet() internal {
        uint256 currentNonce = WalletACleanup(alice).nonce();

        bytes32 message = keccak256(abi.encode("WalletACleanup:initialize", block.chainid, alice, bob, currentNonce));

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletACleanup(alice).initialize(bob, v, r, s);
    }

    function cleanupSigner() internal {
        uint256 currentNonce = WalletACleanup(alice).nonce();

        bytes32 message = keccak256(abi.encode("WalletACleanup:cleanup", block.chainid, alice, currentNonce));

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletACleanup(alice).cleanup(v, r, s);
    }

    function testStorageCollision() public {
        // Step 1: Alice delegates to Wallet A.
        delegateTo(address(walletA));

        // Step 2: Alice authorizes Bob.
        initializeWalletA();

        assertEq(WalletA(alice).authorizedSigner(), bob);

        // Bob is allowed to perform a limited action.
        vm.prank(bob);
        WalletA(alice).limitedAction();

        // Step 3: Alice changes her delegation to Wallet B.
        delegateTo(address(walletB));

        // The old value in slot 0 is now interpreted as admin.
        assertEq(WalletB(alice).admin(), bob);

        // Bob can now perform an admin-only action.
        vm.prank(bob);
        WalletB(alice).adminAction();

        assertEq(WalletB(alice).adminActions(), 1);
    }

    function testOldPermissionReturns() public {
        delegateTo(address(walletA));
        initializeWalletA();

        // Move to B.
        delegateTo(address(walletB));

        // Move back to A.
        delegateTo(address(walletA));

        // Bob's old permission is still stored.
        assertEq(WalletA(alice).authorizedSigner(), bob);

        vm.prank(bob);
        WalletA(alice).limitedAction();
    }

    function testUnauthorizedInitialization() public {
        delegateTo(address(walletA));

        bytes32 message = keccak256(abi.encode("WalletA:initialize", block.chainid, alice, bob));

        // Bob cannot initialize Alice's wallet using Bob's key.
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(0xB0B, message);

        vm.expectRevert("Invalid signature");
        WalletA(alice).initialize(bob, v, r, s);
    }

    function testStoragePersistence() public {
        // Delegate to Wallet A and initialize Bob as signer.
        delegateTo(address(walletA));
        initializeWalletA();

        bytes32 slot = bytes32(uint256(0));

        // Check Alice's storage after using Wallet A.
        bytes32 before = vm.load(alice, slot);
        assertEq(address(uint160(uint256(before))), bob);

        // Switch to Wallet B.
        delegateTo(address(walletB));

        // Alice's storage should not change.
        bytes32 afterB = vm.load(alice, slot);
        assertEq(afterB, before);

        // Switch back to Wallet A.
        delegateTo(address(walletA));

        bytes32 afterA = vm.load(alice, slot);
        assertEq(afterA, before);

        // The implementation contracts have separate storage.
        assertEq(vm.load(address(walletA), slot), bytes32(0));
        assertEq(vm.load(address(walletB), slot), bytes32(0));
    }

    function testNamespacedStorage() public {
        // Alice starts with Wallet A.
        delegateTo(address(walletA));
        initializeWalletA();

        // Bob is stored in Alice's slot 0.
        assertEq(WalletA(alice).authorizedSigner(), bob);

        // Switch to the namespaced version of Wallet B.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));

        // Bob remains in slot 0, but he is not the admin.
        assertEq(address(uint160(uint256(vm.load(alice, bytes32(uint256(0)))))), bob);

        assertEq(WalletBNamespace(alice).admin(), address(0));

        // Bob cannot perform the admin action.
        vm.prank(bob);
        vm.expectRevert("Not admin");
        WalletBNamespace(alice).adminAction();
    }

    function testNamespacedAdminInitialization() public {
        // First use Wallet A to authorize Bob.
        delegateTo(address(walletA));
        initializeWalletA();

        // Move to the namespaced Wallet B.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));

        // Charlie will be the new legitimate administrator.
        address charlie = address(0xC0FFEE);

        bytes32 message = keccak256(abi.encode("WalletBNamespace:initialize", block.chainid, alice, charlie));

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        // Initialize with Alice's authorization.
        WalletBNamespace(alice).initializeAdmin(charlie, v, r, s);

        assertEq(WalletBNamespace(alice).admin(), charlie);

        // Bob should not have admin privileges.
        vm.prank(bob);
        vm.expectRevert("Not admin");
        WalletBNamespace(alice).adminAction();

        // Charlie should have admin privileges.
        vm.prank(charlie);
        assertTrue(WalletBNamespace(alice).adminAction());

        // Wallet A's old storage remains unchanged.
        assertEq(address(uint160(uint256(vm.load(alice, bytes32(uint256(0)))))), bob);
    }

    function testPermissionReturnsWithoutCleanup() public {
        // Start with Wallet A.
        delegateTo(address(cleanupWallet));
        initializeCleanupWallet();

        vm.prank(bob);
        assertTrue(WalletACleanup(alice).limitedAction());

        // Switch to the namespaced Wallet B.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));

        // Switch back without cleaning up.
        delegateTo(address(cleanupWallet));

        // Bob still has his old permission.
        assertEq(WalletACleanup(alice).authorizedSigner(), bob);

        vm.prank(bob);
        assertTrue(WalletACleanup(alice).limitedAction());
    }

    function testCleanupPreventsOldPermission() public {
        delegateTo(address(cleanupWallet));
        initializeCleanupWallet();

        // Alice revokes Bob before redelegating.
        cleanupSigner();

        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        assertEq(WalletACleanup(alice).nonce(), 2);

        // Switch to Wallet B and back.
        WalletBNamespace safeWallet = new WalletBNamespace();

        delegateTo(address(safeWallet));
        delegateTo(address(cleanupWallet));

        // Bob's authorization is still cleared.
        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        // Replay-protection state also survived.
        assertEq(WalletACleanup(alice).nonce(), 2);

        vm.prank(bob);
        vm.expectRevert("Not authorized");
        WalletACleanup(alice).limitedAction();
    }

    function testOldSignatureCannotBeReplayed() public {
        delegateTo(address(cleanupWallet));

        // Save Alice's original initialization signature.
        bytes32 message = keccak256(abi.encode("WalletACleanup:initialize", block.chainid, alice, bob, uint256(0)));

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        // Initialize Bob's permission.
        WalletACleanup(alice).initialize(bob, v, r, s);

        // Alice revokes Bob.
        cleanupSigner();

        // Simulate leaving and returning to this implementation.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));
        delegateTo(address(cleanupWallet));

        // The original signature is no longer valid.
        vm.expectRevert("Invalid signature");
        WalletACleanup(alice).initialize(bob, v, r, s);

        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        assertEq(WalletACleanup(alice).nonce(), 2);

        // A fresh authorization is still possible.
        initializeCleanupWallet();

        assertEq(WalletACleanup(alice).authorizedSigner(), bob);
        assertEq(WalletACleanup(alice).nonce(), 3);
    }
}
