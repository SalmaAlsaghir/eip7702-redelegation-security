// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract WalletACleanup {
    address public authorizedSigner; // slot 0
    uint256 public nonce; // slot 1

    function initialize(address signer, uint8 v, bytes32 r, bytes32 s) external {
        require(authorizedSigner == address(0), "Already initialized");
        require(signer != address(0), "Invalid signer");

        bytes32 message = keccak256(
            abi.encode("WalletACleanup:initialize", block.chainid, address(this), signer, nonce)
        );

        require(ecrecover(message, v, r, s) == address(this), "Invalid signature");

        authorizedSigner = signer;
        nonce++;
    }

    function limitedAction() external view returns (bool) {
        require(msg.sender == authorizedSigner, "Not authorized");
        return true;
    }

    function cleanup(uint8 v, bytes32 r, bytes32 s) external {
        require(authorizedSigner != address(0), "Not initialized");

        bytes32 message = keccak256(
            abi.encode("WalletACleanup:cleanup", block.chainid, address(this), nonce)
        );

        require(ecrecover(message, v, r, s) == address(this), "Invalid signature");

        authorizedSigner = address(0);
        nonce++;
    }
}
