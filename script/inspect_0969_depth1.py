"""read-only: environment, comparison and call opcodes executed by 0xd667 (depth 1) in the 0x0969 tx.

usage: python script/inspect_0969_depth1.py
needs ALCHEMY_RPC_URL in the environment or in .env
"""
import json
import os
import urllib.request

# ---------- configuration ----------
TX = "0x0f296bf344db14dd933ebeffd3a9f4ecee0f5c9950576e6596f660a9adb42f01"
INTERESTING = {"CALLER", "ORIGIN", "ADDRESS", "EQ", "CALL", "STATICCALL", "DELEGATECALL", "REVERT", "RETURN"}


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


# ---------- depth-1 opcodes ----------
logs = rpc("debug_traceTransaction", [TX, {"disableMemory": True, "disableStorage": True}])["structLogs"]
d1 = [s for s in logs if s["depth"] == 1]
print("depth-1 steps:", len(d1), "of", len(logs))
for k, s in enumerate(logs):
    if s["depth"] != 1 or s["op"] not in INTERESTING:
        continue
    st = s["stack"]
    if s["op"] in ("CALLER", "ORIGIN", "ADDRESS"):
        nxt = logs[k + 1]["stack"][-1] if k + 1 < len(logs) else "?"
        print(f"pc {s['pc']:5d} {s['op']:8s} pushes {nxt}")
    elif s["op"] == "EQ":
        print(f"pc {s['pc']:5d} EQ       operands {st[-1]} , {st[-2]}")
    elif s["op"] == "CALL":
        print(f"pc {s['pc']:5d} CALL     gas {st[-1]} to {st[-2]} value {st[-3]}")
    else:
        print(f"pc {s['pc']:5d} {s['op']}")
