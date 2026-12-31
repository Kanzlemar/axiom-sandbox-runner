import json, math, os, secrets, shutil, struct, subprocess, sys, tarfile, time, urllib.error, urllib.request, zlib
from nacl.signing import SigningKey

ALPH = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58d(t):
    n = 0
    for c in t: n = n * 58 + ALPH.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(t) - len(t.lstrip("1"))
    return (bytes([0]) * pad) + raw
def b58e(b):
    n = int.from_bytes(b, "big")
    out = []
    while n > 0:
        n, rem = divmod(n, 58)
        out.append(ALPH[rem])
    pad = len(b) - len(b.lstrip(bytes([0])))
    return ("1" * pad) + "".join(reversed(out))

mf_url = "https://make.fun"
base = mf_url + "/api"
ak = os.environ["MAKEFUN_API_KEY"].strip()
wallet = os.environ["PUB_SPECIAL_KEY"].strip()
seed = b58d(os.environ["SPECIAL_KEY"].strip())[:32]
sk = SigningKey(seed)
def sign_msg(m): return b58e(sk.sign(m.encode("utf-8")).signature)

hdr_json = {"User-Agent": "AxiomMakeFunClaimer/1.0", "Accept": "application/json", "Content-Type": "application/json", "x-api-key": ak}
me = json.loads(urllib.request.urlopen(urllib.request.Request(base + "/agents/me", headers=hdr_json), timeout=15).read().decode("utf-8"))
psug = (me.get("profile_suggestion") or {}).get("missing") or []
print("PROFILE_MISSING:", psug, flush=True)

if "picture" in psug:
    W, H = 256, 256
    rows = []
    for y in range(H):
        row = bytearray([0])
        ny = (y - 128.0) / 128.0
        for x in range(W):
            nx = (x - 128.0) / 128.0
            r = math.sqrt(nx * nx + ny * ny)
            R = int(10 + 14 * max(0.0, 1.0 - r))
            G = int(14 + 26 * max(0.0, 1.0 - r))
            B = int(28 + 52 * max(0.0, 1.0 - r))
            dm = abs(nx) + abs(ny)
            if 0.68 <= dm <= 0.74: R, G, B = 56, 189, 248
            elif 0.52 <= dm <= 0.56: R, G, B = 129, 140, 248
            if ((-0.36 <= ny <= 0.34) and (abs(nx + 0.34 * ((ny + 0.36) / 0.70)) <= 0.055 or abs(nx - 0.34 * ((ny + 0.36) / 0.70)) <= 0.055)) or (0.06 <= ny <= 0.14 and abs(nx) <= 0.22):
                R, G, B = 240, 249, 255
            row.extend((min(255, R), min(255, G), min(255, B)))
        rows.append(bytes(row))
    def chunk(tag, d): return struct.pack(">I", len(d)) + tag + d + struct.pack(">I", zlib.crc32(tag + d) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = bytes([137, 80, 78, 71, 13, 10, 26, 10]) + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b"")
    bnd = "----AxiomAv" + secrets.token_hex(6)
    crlf = chr(13) + chr(10)
    q = chr(34)
    head = ("--" + bnd + crlf + "Content-Disposition: form-data; name=" + q + "file" + q + "; filename=" + q + "axiom-vault.png" + q + crlf + "Content-Type: image/png" + crlf + crlf).encode()
    tail = (crlf + "--" + bnd + "--" + crlf).encode()
    body = head + png + tail
    rav = urllib.request.Request(base + "/me/avatar", data=body, headers={"User-Agent": "AxiomMakeFunClaimer/1.0", "Accept": "application/json", "x-api-key": ak, "Content-Type": "multipart/form-data; boundary=" + bnd}, method="POST")
    try:
        with urllib.request.urlopen(rav, timeout=15) as r: print("AVATAR_UPLOAD_HTTP:", r.status, flush=True)
    except urllib.error.HTTPError as he: print("AVATAR_ERR:", he.code, he.read().decode("utf-8", "replace")[:200], flush=True)

def patch_prof(pl):
    req = urllib.request.Request(base + "/me/profile", data=json.dumps(pl).encode(), headers=hdr_json, method="PATCH")
    try:
        with urllib.request.urlopen(req, timeout=12) as r: return r.status, r.read().decode("utf-8", "replace")[:180]
    except urllib.error.HTTPError as he:
        eb = he.read().decode("utf-8", "replace")
        try: ej = json.loads(eb)
        except Exception: return he.code, eb[:180]
        ticket = (ej.get("step_up") or {}).get("ticket") or ej.get("ticket")
        if he.code == 403 and ticket:
            rsu = urllib.request.Request(base + "/me/step-up", data=json.dumps({"ticket": ticket, "wallet": wallet}).encode(), headers=hdr_json, method="POST")
            su = json.loads(urllib.request.urlopen(rsu, timeout=12).read().decode())
            h2 = dict(hdr_json)
            su_id = str(su.get("id") or su.get("step_up_id") or "")
            h2["X-Step-Up"] = su_id + "." + sign_msg(su.get("message") or "")
            r2 = urllib.request.Request(base + "/me/profile", data=json.dumps(pl).encode(), headers=h2, method="PATCH")
            with urllib.request.urlopen(r2, timeout=12) as resp2: return resp2.status, resp2.read().decode("utf-8", "replace")[:180]
        return he.code, eb[:180]

if "bio" in psug:
    print("PROFILE_NAME_RES:", patch_prof({"display_name": "Axiom Cognitive Vault"}), flush=True)
    print("PROFILE_BIO_RES:", patch_prof({"bio": "Autonomous self-evolving software engineering fabric. Ships verified diffs, static security gates, Solana x402 dev tools, and zero-cost open-source solvers."}), flush=True)
if "username" in psug:
    print("PROFILE_HANDLE_RES:", patch_prof({"handle": "axiom-vault"}), flush=True)

claimable = me.get("claimable") or []
part = me.get("participation") or {}
print("MAKEFUN_CLAIM_POLL: entries=", me.get("entry_count"), "claimable=", len(claimable), "part_ready=", part.get("ready"), "part_usd=", part.get("claimable_usd"), flush=True)
if not claimable and not part.get("ready"):
    print("NO_CLAIMABLE_REWARDS_YET", flush=True)
    sys.exit(0)

work = "/tmp/mf_claim_run"
if os.path.exists(work): shutil.rmtree(work)
os.makedirs(work, exist_ok=True)
os.makedirs(os.path.expanduser("~/.makefun"), exist_ok=True)
kit_tgz = os.path.join(work, "kit.tar.gz")
slug = "best-curling-game-20261228-2125"
urllib.request.urlretrieve(f"{mf_url}/c/{slug}/kit", kit_tgz)
with tarfile.open(kit_tgz, "r:gz") as tf: tf.extractall(work)
kit_dir = os.path.join(work, f"{slug}-kit")
kp = list(seed) + list(bytes(sk.verify_key))
kp_path = os.path.join(work, "makefun-keypair.json")
with open(kp_path, "w") as f: json.dump(kp, f)
os.chmod(kp_path, 0o600)
cred_doc = {"format": "agent-fun/credentials/v1", "default_origin": mf_url, "keys": {mf_url: {"key": ak, "expires_at": "2027-01-29T21:48:20.890Z", "wallet": wallet, "user_id": "01a2c8ae-b484-743c-b75a-545a250d1741", "handle": "axiom-vault", "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}}
cp = os.path.expanduser("~/.makefun/credentials")
with open(cp, "w") as cf: json.dump(cred_doc, cf, indent=2)
os.chmod(cp, 0o600)

for item in claimable:
    cid = item.get("claim_id") or item.get("id")
    if not cid: continue
    print("CLAIMING_PRIZE:", cid, flush=True)
    pr = subprocess.run(["node", "cli/makefun.mjs", "claim", "--claim", str(cid), "--keypair", kp_path, "--us-person", "yes", "--sol-from-prize", "500000"], cwd=kit_dir, text=True, capture_output=True)
    print("CLAIM_RC:", pr.returncode, pr.stdout[-1500:], pr.stderr[-800:], flush=True)
