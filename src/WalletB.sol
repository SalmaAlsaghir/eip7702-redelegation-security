// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract WalletB {
    address public admin; // slot 0
    uint256 public adminActions; // slot 1

    function adminAction() external {
        require(msg.sender == admin, "Not admin");
        adminActions++;
    }
}
