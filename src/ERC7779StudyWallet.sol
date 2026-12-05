// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// these contracts are intentionally small research examples, not production wallets.
interface IStudyInteroperableAccount {
    function accountId() external view returns (string memory);
    function accountStorageBases() external view returns (bytes32[] memory);
}

contract ERC7779StudyWallet is IStudyInteroperableAccount {
    struct WalletState {
        address signer;
        uint256 nonce;
    }

    struct StorageRegistry {
        bytes32[] bases;
    }

    bytes32 public immutable walletBase;

    constructor(bytes32 base) {
        require(base != bytes32(0), "Invalid base");
        walletBase = base;
    }

    function _state() internal view returns (WalletState storage state) {
        bytes32 slot = walletBase;
        assembly {
            state.slot := slot
        }
    }

    function _registry() internal pure returns (StorageRegistry storage registry) {
        bytes32 slot = bytes32(
            uint256(
                keccak256(
                    abi.encode(
                        uint256(keccak256(bytes("InteroperableDelegatedAccount.ERC.Storage"))) - 1
                    )
                )
            ) & ~uint256(0xff)
        );
        assembly {
            registry.slot := slot
        }
    }

    function accountId() external pure override returns (string memory) {
        return "ERC7779StudyWallet";
    }

    function accountStorageBases() external view override returns (bytes32[] memory) {
        return _registry().bases;
    }

    function signer() external view returns (address) {
        return _state().signer;
    }

    function nonce() external view returns (uint256) {
        return _state().nonce;
    }

    function initialize(address newSigner, uint8 v, bytes32 r, bytes32 s) external {
        WalletState storage state = _state();
        require(state.signer == address(0), "Already initialized");
        require(newSigner != address(0), "Invalid signer");

        bytes32 message = keccak256(
            abi.encode(
                "ERC7779StudyWallet:initialize",
                block.chainid,
                address(this),
                walletBase,
                newSigner,
                state.nonce
            )
        );
        require(ecrecover(message, v, r, s) == address(this), "Invalid signature");

        state.signer = newSigner;
        state.nonce++;
        _recordBase();
    }

    function onRedelegation() external virtual returns (bool) {
        // the EOA must authorize this self-call before migrating.
        require(msg.sender == address(this), "Not account owner");
        _state().signer = address(0);
        return true;
    }

    function _recordBase() internal {
        StorageRegistry storage registry = _registry();
        for (uint256 i = 0; i < registry.bases.length; i++) {
            if (registry.bases[i] == walletBase) return;
        }
        registry.bases.push(walletBase);
    }
}

contract ERC7779UnsafeCleanupWallet is ERC7779StudyWallet {
    constructor(bytes32 base) ERC7779StudyWallet(base) {}

    function onRedelegation() external override returns (bool) {
        require(msg.sender == address(this), "Not account owner");
        WalletState storage state = _state();
        state.signer = address(0);
        state.nonce = 0; // unsafe: resets consumed signature history.
        return true;
    }
}
