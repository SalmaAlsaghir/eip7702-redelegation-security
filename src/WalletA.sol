// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract WalletA {
    address public authorizedSigner; // slot 0

    event LimitedAction(address caller);

    function initialize(address signer, uint8 v, bytes32 r, bytes32 s) external {
        require(authorizedSigner == address(0), "Already initialized");
        require(signer != address(0), "Invalid signer");

        bytes32 message = keccak256(
            abi.encode("WalletA:initialize", block.chainid, address(this), signer)
        );

        require(ecrecover(message, v, r, s) == address(this), "Invalid signature");

        authorizedSigner = signer;
    }

    function limitedAction() external {
        require(msg.sender == authorizedSigner, "Not authorized");
        emit LimitedAction(msg.sender);
    }
}
