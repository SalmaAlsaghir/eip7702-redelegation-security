// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";

// Hypothetical unsafe wallet, NOT a deployed wallet.
contract HypotheticalUnsafeWallet {
    address public owner; // Storage slot 0

    function protectedAction() external view returns (bool) {
        require(msg.sender == owner, "not owner");
        return true;
    }
}

// Hypothetical namespaced wallet, NOT Coinbase/MetaMask.
contract HypotheticalNamespacedWallet {
    struct Layout {
        address owner;
    }

    function _layout()
        internal
        pure
        returns (Layout storage l)
    {
        uint256 base = uint256(
            keccak256("crypto.project.namespaced.wallet")
        );

        bytes32 slot = bytes32(
            uint256(keccak256(abi.encode(base - 1)))
                & ~uint256(0xff)
        );

        assembly {
            l.slot := slot
        }
    }

    function owner() public view returns (address) {
        return _layout().owner;
    }

    function protectedAction() external view returns (bool) {
        require(msg.sender == _layout().owner, "not owner");
        return true;
    }
}

contract MainnetInformedMigrationTest is Test {
    address constant AUTHORITY =
        0x2A757a8EC9f4271de6c5BA4FB1a2EFE30384af02;

    address constant DESTINATION =
        0x8863786beBE8eB9659DF00b49f8f1eeEc7e2C8c1;

    address constant ORIGINAL_DELEGATE =
        0xfc2C64cE1C098A7328874Dd09d9a71E306D1a948;

    uint256 constant HISTORICAL_BLOCK = 25604759;

    bytes32 expectedSlot;

    function setUp() public {
        vm.createSelectFork(
            vm.envString("ALCHEMY_RPC_URL"),
            HISTORICAL_BLOCK
        );

        expectedSlot = bytes32(
            uint256(uint160(DESTINATION)) | (uint256(1) << 160)
        );
    }

    function testHistoricalMainnetState() public {
        assertEq(vm.load(AUTHORITY, bytes32(0)), expectedSlot);

        assertEq(
            AUTHORITY.code,
            abi.encodePacked(hex"ef0100", ORIGINAL_DELEGATE)
        );
    }

    function testHypotheticalUnsafeMigration() public {
        HypotheticalUnsafeWallet wallet =
            new HypotheticalUnsafeWallet();

        // Hypothetical redelegation; affects the local fork only.
        vm.etch(
            AUTHORITY,
            abi.encodePacked(hex"ef0100", address(wallet))
        );

        // The forwarding destination becomes the wallet owner.
        assertEq(HypotheticalUnsafeWallet(AUTHORITY).owner(), DESTINATION);

        vm.prank(DESTINATION);
        assertTrue(
            HypotheticalUnsafeWallet(AUTHORITY).protectedAction()
        );

        // Existing slot remains untouched.
        assertEq(vm.load(AUTHORITY, bytes32(0)), expectedSlot);
    }

    function testHypotheticalNamespacedMigration() public {
        HypotheticalNamespacedWallet wallet =
            new HypotheticalNamespacedWallet();

        vm.etch(
            AUTHORITY,
            abi.encodePacked(hex"ef0100", address(wallet))
        );

        // The old forwarding destination is NOT inherited as owner.
        assertEq(
            HypotheticalNamespacedWallet(AUTHORITY).owner(),
            address(0)
        );

        vm.prank(DESTINATION);
        vm.expectRevert("not owner");

        HypotheticalNamespacedWallet(AUTHORITY).protectedAction();

        assertEq(vm.load(AUTHORITY, bytes32(0)), expectedSlot);
    }
}
