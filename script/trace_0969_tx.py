"""read-only: status, call tree and storage ops of the 0xd667 tx that called into 0x0969.

usage: python script/trace_0969_tx.py
needs ALCHEMY_RPC_URL in the environment or in .env
"""
import json
import os
import urllib.request

# ---------- configuration ----------
TX = "0x0f296bf344db14dd933ebeffd3a9f4ecee0f5c9950576e6596f660a9adb42f01"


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
    out = json.load(urllib.request.urlopen(req))
    return out.get("result", out)


# ---------- transaction and receipt ----------
tx = rpc("eth_getTransactionByHash", [TX])
rc = rpc("eth_getTransactionReceipt", [TX])
data = tx["input"]
print("from", tx["from"], "to", tx["to"], "type", tx["type"], "block", int(tx["blockNumber"], 16))
print("status", rc["status"], "gasUsed", int(rc["gasUsed"], 16), "logs", len(rc["logs"]))
print("authorizationList", json.dumps(tx.get("authorizationList"), indent=1))
print("calldata bytes", (len(data) - 2) // 2, "selector", data[:10])
print("first arg word (address if execute(address,bytes)): 0x" + data[10 + 24:10 + 64])
print("calldata:", data[:400])


# ---------- call tree ----------
def show(node, depth=0):
    pad = "  " * depth
    print(f"{pad}{node['type']} {node['from']} -> {node.get('to')} input {node.get('input', '')[:10]} "
          f"error={node.get('error')} revert={node.get('revertReason')} out={str(node.get('output'))[:70]}")
    for c in node.get("calls", []):
        show(c, depth + 1)


print("\n--- call tree ---")
show(rpc("debug_traceTransaction", [TX, {"tracer": "callTracer"}]))

# ---------- storage ops from the struct logger ----------
print("\n--- SLOAD / SSTORE (depth, pc, key) ---")
logs = rpc("debug_traceTransaction", [TX, {"disableMemory": True, "disableStorage": True}])["structLogs"]
for k, step in enumerate(logs):
    if step["op"] in ("SLOAD", "SSTORE"):
        key = step["stack"][-1]
        extra = ""
        if step["op"] == "SSTORE":
            extra = " value " + step["stack"][-2]
        elif k + 1 < len(logs) and logs[k + 1].get("stack"):
            extra = " loaded " + logs[k + 1]["stack"][-1]
        print(f"{step['op']} depth {step['depth']} pc {step['pc']} key {key}{extra}")
print("total steps", len(logs))
