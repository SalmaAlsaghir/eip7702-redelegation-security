import json
import urllib.request

import rlp
from eth_keys import keys
from eth_utils import keccak

RPC_URL = "https://ethereum-rpc.publicnode.com"
TX_HASH = "0xcf3a4ad00c2300e073f5de490ca663c62ad59ffdba3704d4ffaf21375fa011d8"


def rpc(method, params):
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params
    }).encode()

    request = urllib.request.Request(
        RPC_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)

    if "error" in result:
        raise RuntimeError(result["error"])

    return result["result"]


def recover_authority(auth):
    chain_id = int(auth["chainId"], 16)
    target = bytes.fromhex(auth["address"][2:])
    nonce = int(auth["nonce"], 16)

    message = b"\x05" + rlp.encode([
        chain_id,
        target,
        nonce,
    ])

    digest = keccak(message)

    signature = keys.Signature(vrs=(
        int(auth["yParity"], 16),
        int(auth["r"], 16),
        int(auth["s"], 16),
    ))

    signer = signature.recover_public_key_from_msg_hash(
        digest
    ).to_checksum_address()

    return signer


tx = rpc("eth_getTransactionByHash", [TX_HASH])
receipt = rpc("eth_getTransactionReceipt", [TX_HASH])

assert tx is not None, "Transaction not found"
assert int(tx["type"], 16) == 4, "Not an EIP-7702 transaction"

authorizations = tx["authorizationList"]

print("Block:", int(tx["blockNumber"], 16))
print("Transaction:", TX_HASH)
print("Transaction sender:", tx["from"])
print(
    "Receipt status:",
    int(receipt["status"], 16) if receipt else "Unavailable (RPC returned null)"
)
print("Authorization tuples:", len(authorizations))

for i, auth in enumerate(authorizations, start=1):
    signer = recover_authority(auth)
    target = auth["address"]

    print(f"\nAuthorization {i}")
    print("  Authorizing EOA:", signer)
    print("  Delegate target:", target)
    print("  Authorization nonce:", int(auth["nonce"], 16))
    print("  Chain ID:", int(auth["chainId"], 16))
    print("  Clears delegation:", int(target, 16) == 0)
