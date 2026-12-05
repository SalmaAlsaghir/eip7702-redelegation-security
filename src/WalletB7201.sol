// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract WalletB7201 {
    /// @custom:storage-location erc7201:crypto.project.walletB7201
    struct WalletStorage {
        address admin;
        uint256 adminActions;
    }

    function storageLocation() public pure returns (bytes32) {
        return keccak256(
            abi.encode(uint256(keccak256(bytes("crypto.project.walletB7201"))) - 1)
        ) & ~bytes32(uint256(0xff));
    }

    function _getStorage() private pure returns (WalletStorage storage data) {
        bytes32 slot = storageLocation();

        assembly {
            data.slot := slot
        }
    }

    function admin() public view returns (address) {
        return _getStorage().admin;
    }

    function adminActions() public view returns (uint256) {
        return _getStorage().adminActions;
    }

    function initializeAdmin(address newAdmin, uint8 v, bytes32 r, bytes32 s) external {
        WalletStorage storage data = _getStorage();

        require(data.admin == address(0), "Already initialized");
        require(newAdmin != address(0), "Invalid admin");

        bytes32 message = keccak256(
            abi.encode("WalletB7201:initialize", block.chainid, address(this), newAdmin)
        );

        require(ecrecover(message, v, r, s) == address(this), "Invalid signature");

        data.admin = newAdmin;
    }

    function adminAction() external {
        WalletStorage storage data = _getStorage();

        require(msg.sender == data.admin, "Not admin");

        data.adminActions++;
    }
}
