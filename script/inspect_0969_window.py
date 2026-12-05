"""read-only: list 0x0969 function selectors and txs touching account 0xd667
in the blocks where 0x0969 was its delegate.

usage: python script/inspect_0969_window.py
needs ALCHEMY_RPC_URL in the environment or in .env
"""
import json
import os
import urllib.request

# ---------- configuration ----------
DELEGATE = "0x096965cceb716c99256a0fe5994873c184a8b1a6"
ACCOUNT = "0xd667f4af893a6030c4c731abf361f5c5920b3903"
FIRST, LAST = 25604896, 25604903  # covers 0x0969 tenure (blocks 25604897-25604901)


# ---------- rpc ----------
def rpc_url():
    # env first, then a simple .env parse
    url = os.environ.get("ALCHEMY_RPC_URL")
    if url:
        return url
    for line in open(".env"):
        if line.startswith("ALCHEMY_RPC_URL"):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("ALCHEMY_RPC_URL not found")


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(rpc_url(), body, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))["result"]


# ---------- selectors in the delegate ----------
code = bytes.fromhex(rpc("eth_getCode", [DELEGATE, hex(FIRST + 1)])[2:])
i, prev, sels = 0, None, []
while i < len(code):
    op = code[i]
    if 0x60 <= op <= 0x7F:
        n = op - 0x5F
        prev = (n, code[i + 1:i + 1 + n].hex())
        i += 1 + n
        continue
    # dispatcher pattern: PUSH4 <selector> followed by EQ (0x14)
    if op == 0x14 and prev and prev[0] == 4:
        sels.append("0x" + prev[1])
    prev = None
    i += 1
print("selectors in 0x0969 (look up on 4byte.directory):")
for s in sorted(set(sels)):
    print("  ", s)

# ---------- transactions touching the account ----------
print(f"\ntxs involving {ACCOUNT} in blocks {FIRST}-{LAST}:")
found = False
for blk in range(FIRST, LAST + 1):
    block = rpc("eth_getBlockByNumber", [hex(blk), True])
    for tx in block["transactions"]:
        frm, to = tx["from"].lower(), (tx.get("to") or "").lower()
        auths = tx.get("authorizationList") or []
        in_auth = any(a.get("address", "").lower() == DELEGATE for a in auths)
        if ACCOUNT in (frm, to) or in_auth:
            found = True
            print(f"  block {blk} idx {int(tx['transactionIndex'], 16)} type {tx['type']} "
                  f"from {frm} to {to or 'none'} selector {tx['input'][:10]} "
                  f"auths {len(auths)} hash {tx['hash']}")
if not found:
    print("  none")
