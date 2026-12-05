"""read-only: print the instructions preceding each SLOAD/SSTORE in given delegates.

usage: python script/inspect_delegate_slots.py
needs ALCHEMY_RPC_URL in the environment or in .env
"""
import json
import os
import urllib.request

# ---------- configuration ----------
BLOCK = 25604897  # block where 0xd667 was delegated to 0x0969
DELEGATES = {
    "0x0969 (unknown)": "0x096965cceb716c99256a0fe5994873c184a8b1a6",
    "0x88cf (family)":  "0x88cf071b4bf5facab6712070a671f71282188d46",
    "0x0727 (6/2)":     "0x0727ca41efc85f75cef26ee48f825893b4836786",
}
WINDOW = 6  # instructions shown before each storage opcode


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


def get_code(addr):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_getCode",
                       "params": [addr, hex(BLOCK)]}).encode()
    req = urllib.request.Request(rpc_url(), body, {"Content-Type": "application/json"})
    return bytes.fromhex(json.load(urllib.request.urlopen(req))["result"][2:])


# ---------- disassembly ----------
def disassemble(code):
    # returns list of (offset, name, push_data_hex); skips push data properly
    out, i = [], 0
    while i < len(code):
        op = code[i]
        if op == 0x5F:
            out.append((i, "PUSH0", ""))
            i += 1
        elif 0x60 <= op <= 0x7F:
            n = op - 0x5F
            out.append((i, f"PUSH{n}", code[i + 1:i + 1 + n].hex()))
            i += 1 + n
        else:
            names = {0x54: "SLOAD", 0x55: "SSTORE", 0xF4: "DELEGATECALL", 0xF2: "CALLCODE"}
            out.append((i, names.get(op, f"0x{op:02x}"), ""))
            i += 1
    return out


# ---------- main ----------
for label, addr in DELEGATES.items():
    code = get_code(addr)
    ins = disassemble(code)
    print(f"\n===== {label} {addr} ({len(code)} bytes) =====")
    for k, (off, name, data) in enumerate(ins):
        if name in ("SLOAD", "SSTORE"):
            window = ins[max(0, k - WINDOW):k + 1]
            text = " ; ".join(f"{n}{(' ' + d) if d else ''}" for _, n, d in window)
            print(f"{name} @0x{off:04x}: {text}")
