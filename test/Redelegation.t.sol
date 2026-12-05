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

        bytes32 message = keccak256(
            abi.encode("WalletACleanup:initialize", block.chainid, alice, bob, currentNonce)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletACleanup(alice).initialize(bob, v, r, s);
    }

    function cleanupSigner() internal {
        uint256 currentNonce = WalletACleanup(alice).nonce();

        bytes32 message = keccak256(
            abi.encode("WalletACleanup:cleanup", block.chainid, alice, currentNonce)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        WalletACleanup(alice).cleanup(v, r, s);
    }

    function testStorageCollision() public {
        // step 1: alice delegates to wallet a.
        delegateTo(address(walletA));

        // step 2: alice authorizes bob.
        initializeWalletA();

        assertEq(WalletA(alice).authorizedSigner(), bob);

        // bob is allowed to perform a limited action.
        vm.prank(bob);
        WalletA(alice).limitedAction();

        // step 3: alice changes her delegation to wallet b.
        delegateTo(address(walletB));

        // the old value in slot 0 is now interpreted as admin.
        assertEq(WalletB(alice).admin(), bob);

        // bob can now perform an admin-only action.
        vm.prank(bob);
        WalletB(alice).adminAction();

        assertEq(WalletB(alice).adminActions(), 1);
    }

    function testOldPermissionReturns() public {
        delegateTo(address(walletA));
        initializeWalletA();

        // move to b.
        delegateTo(address(walletB));

        // move back to a.
        delegateTo(address(walletA));

        // bob's old permission is still stored.
        assertEq(WalletA(alice).authorizedSigner(), bob);

        vm.prank(bob);
        WalletA(alice).limitedAction();
    }

    function testUnauthorizedInitialization() public {
        delegateTo(address(walletA));

        bytes32 message = keccak256(abi.encode("WalletA:initialize", block.chainid, alice, bob));

        // bob cannot initialize alice's wallet using bob's key.
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(0xB0B, message);

        vm.expectRevert("Invalid signature");
        WalletA(alice).initialize(bob, v, r, s);
    }

    function testStoragePersistence() public {
        // delegate to wallet a and initialize bob as signer.
        delegateTo(address(walletA));
        initializeWalletA();

        bytes32 slot = bytes32(uint256(0));

        // check alice's storage after using wallet a.
        bytes32 before = vm.load(alice, slot);
        assertEq(address(uint160(uint256(before))), bob);

        // switch to wallet b.
        delegateTo(address(walletB));

        // alice's storage should not change.
        bytes32 afterB = vm.load(alice, slot);
        assertEq(afterB, before);

        // switch back to wallet a.
        delegateTo(address(walletA));

        bytes32 afterA = vm.load(alice, slot);
        assertEq(afterA, before);

        // the implementation contracts have separate storage.
        assertEq(vm.load(address(walletA), slot), bytes32(0));
        assertEq(vm.load(address(walletB), slot), bytes32(0));
    }

    function testNamespacedStorage() public {
        // alice starts with wallet a.
        delegateTo(address(walletA));
        initializeWalletA();

        // bob is stored in alice's slot 0.
        assertEq(WalletA(alice).authorizedSigner(), bob);

        // switch to the namespaced version of wallet b.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));

        // bob remains in slot 0, but he is not the admin.
        assertEq(address(uint160(uint256(vm.load(alice, bytes32(uint256(0)))))), bob);

        assertEq(WalletBNamespace(alice).admin(), address(0));

        // bob cannot perform the admin action.
        vm.prank(bob);
        vm.expectRevert("Not admin");
        WalletBNamespace(alice).adminAction();
    }

    function testNamespacedAdminInitialization() public {
        // first use wallet a to authorize bob.
        delegateTo(address(walletA));
        initializeWalletA();

        // move to the namespaced wallet b.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));

        // charlie will be the new legitimate administrator.
        address charlie = address(0xC0FFEE);

        bytes32 message = keccak256(
            abi.encode("WalletBNamespace:initialize", block.chainid, alice, charlie)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        // initialize with alice's authorization.
        WalletBNamespace(alice).initializeAdmin(charlie, v, r, s);

        assertEq(WalletBNamespace(alice).admin(), charlie);

        // bob should not have admin privileges.
        vm.prank(bob);
        vm.expectRevert("Not admin");
        WalletBNamespace(alice).adminAction();

        // charlie should have admin privileges.
        vm.prank(charlie);
        assertTrue(WalletBNamespace(alice).adminAction());

        // wallet a's old storage remains unchanged.
        assertEq(address(uint160(uint256(vm.load(alice, bytes32(uint256(0)))))), bob);
    }

    function testPermissionReturnsWithoutCleanup() public {
        // start with wallet a.
        delegateTo(address(cleanupWallet));
        initializeCleanupWallet();

        vm.prank(bob);
        assertTrue(WalletACleanup(alice).limitedAction());

        // switch to the namespaced wallet b.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));

        // switch back without cleaning up.
        delegateTo(address(cleanupWallet));

        // bob still has his old permission.
        assertEq(WalletACleanup(alice).authorizedSigner(), bob);

        vm.prank(bob);
        assertTrue(WalletACleanup(alice).limitedAction());
    }

    function testCleanupPreventsOldPermission() public {
        delegateTo(address(cleanupWallet));
        initializeCleanupWallet();

        // alice revokes bob before redelegating.
        cleanupSigner();

        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        assertEq(WalletACleanup(alice).nonce(), 2);

        // switch to wallet b and back.
        WalletBNamespace safeWallet = new WalletBNamespace();

        delegateTo(address(safeWallet));
        delegateTo(address(cleanupWallet));

        // bob's authorization is still cleared.
        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        // replay-protection state also survived.
        assertEq(WalletACleanup(alice).nonce(), 2);

        vm.prank(bob);
        vm.expectRevert("Not authorized");
        WalletACleanup(alice).limitedAction();
    }

    function testOldSignatureCannotBeReplayed() public {
        delegateTo(address(cleanupWallet));

        // save alice's original initialization signature.
        bytes32 message = keccak256(
            abi.encode("WalletACleanup:initialize", block.chainid, alice, bob, uint256(0))
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(aliceKey, message);

        // initialize bob's permission.
        WalletACleanup(alice).initialize(bob, v, r, s);

        // alice revokes bob.
        cleanupSigner();

        // simulate leaving and returning to this implementation.
        WalletBNamespace safeWallet = new WalletBNamespace();
        delegateTo(address(safeWallet));
        delegateTo(address(cleanupWallet));

        // the original signature is no longer valid.
        vm.expectRevert("Invalid signature");
        WalletACleanup(alice).initialize(bob, v, r, s);

        assertEq(WalletACleanup(alice).authorizedSigner(), address(0));

        assertEq(WalletACleanup(alice).nonce(), 2);

        // a fresh authorization is still possible.
        initializeCleanupWallet();

        assertEq(WalletACleanup(alice).authorizedSigner(), bob);
        assertEq(WalletACleanup(alice).nonce(), 3);
    }
}
