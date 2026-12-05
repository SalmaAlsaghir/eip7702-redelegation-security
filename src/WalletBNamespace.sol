// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract WalletBNamespace {
    bytes32 private constant ADMIN_SLOT = keccak256("crypto.project.walletB.admin");

    function admin() public view returns (address result) {
        bytes32 slot = ADMIN_SLOT;

        assembly {
            result := sload(slot)
        }
    }

    function initializeAdmin(address newAdmin, uint8 v, bytes32 r, bytes32 s) external {
        require(admin() == address(0), "Already initialized");
        require(newAdmin != address(0), "Invalid admin");

        bytes32 message = keccak256(
            abi.encode("WalletBNamespace:initialize", block.chainid, address(this), newAdmin)
        );

        require(ecrecover(message, v, r, s) == address(this), "Invalid signature");

        bytes32 slot = ADMIN_SLOT;

        assembly {
            sstore(slot, newAdmin)
        }
    }

    function adminAction() external view returns (bool) {
        require(msg.sender == admin(), "Not admin");
        return true;
    }
}
