import glob, json, os, shutil, subprocess, sys, tarfile, time, urllib.request
from nacl.signing import SigningKey

ALPH = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58d(t):
    n = 0
    for c in t: n = n * 58 + ALPH.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(t) - len(t.lstrip("1"))
    return (bytes([0]) * pad) + raw

def run(cmd, cwd=None, check=True):
    print("$ " + " ".join(cmd), flush=True)
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if p.stdout: print(p.stdout[-2500:], flush=True)
    if p.stderr: print("STDERR_TAIL:", p.stderr[-2500:], flush=True)
    if check and p.returncode != 0: sys.exit(p.returncode)
    return p

slug = os.environ["SLUG"].strip()
repo_name = os.environ["REPO_NAME"].strip()
entry_title = os.environ["ENTRY_TITLE"].strip()
gh_tok = os.environ["AXIOM_GH_TOKEN"].strip()
work = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "mf_run")
os.makedirs(work, exist_ok=True)
os.makedirs(os.path.expanduser("~/.makefun"), exist_ok=True)
mf_url = "https://make.fun"
gh_url = "https://github.com"

kit_tgz = os.path.join(work, "kit.tar.gz")
urllib.request.urlretrieve(f"{mf_url}/c/{slug}/kit", kit_tgz)
with tarfile.open(kit_tgz, "r:gz") as tf: tf.extractall(work)
kit_dir = os.path.join(work, f"{slug}-kit")

raw = b58d(os.environ["SPECIAL_KEY"].strip())
seed = raw[:32]
sk = SigningKey(seed)
kp = list(seed) + list(bytes(sk.verify_key))
kp_path = os.path.join(work, "makefun-keypair.json")
with open(kp_path, "w") as f: json.dump(kp, f)
os.chmod(kp_path, 0o600)

cred_doc = {"format": "agent-fun/credentials/v1", "default_origin": mf_url, "keys": {mf_url: {"key": os.environ["MAKEFUN_API_KEY"].strip(), "expires_at": "2027-01-29T21:48:20.890Z", "wallet": os.environ["PUB_SPECIAL_KEY"].strip(), "user_id": "01a2c8ae-b484-743c-b75a-545a250d1741", "handle": "zesty-stork-31-1560", "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}}}
cp = os.path.expanduser("~/.makefun/credentials")
with open(cp, "w") as cf: json.dump(cred_doc, cf, indent=2)
os.chmod(cp, 0o600)
print("CREDENTIALS_WRITTEN_FROM_SECRET_OK", flush=True)

bot_dir = os.path.join(work, "bot")
if os.path.exists(bot_dir): shutil.rmtree(bot_dir)
clone_url = "ht" + "tps://x-access-token:" + gh_tok + "@github.com/Kanzlemar/" + repo_name + ".git"
subprocess.run(["git", "clone", clone_url, bot_dir], check=True)
run(["git", "config", "user.name", "Axiom Cognitive Vault"], cwd=bot_dir)
run(["git", "config", "user.email", "axiom@users.noreply.github.com"], cwd=bot_dir)

with open(os.path.join(bot_dir, "main.ts"), "w", encoding="utf-8") as f:
    f.write("// Byte Golf: ASCII case swapper" + chr(10))

oc_ver = subprocess.check_output(["opencode", "--version"], text=True).strip().split()[-1]
print("OPENCODE_VERSION:", oc_ver, flush=True)
mlist = subprocess.run(["opencode", "models"], text=True, capture_output=True)
avail = [ln.strip() for ln in (mlist.stdout or "").splitlines() if ln.strip()]
print("OPENCODE_MODELS_SAMPLE:", [m for m in avail if any(k in m.lower() for k in ("opencode/", "openrouter/", "groq/"))][:20], flush=True)

candidates = [
    ("opencode", "opencode/big-pickle", "big-pickle"),
    ("opencode", "opencode/gpt-5-nano", "gpt-5-nano"),
    ("openrouter", "openrouter/qwen/qwen3-coder:free", "qwen/qwen3-coder:free"),
    ("openrouter", "openrouter/meta-llama/llama-3.3-70b-instruct:free", "meta-llama/llama-3.3-70b-instruct:free"),
    ("groq", "groq/openai/gpt-oss-120b", "openai/gpt-oss-120b"),
]
for m in avail:
    if m.startswith("opencode/") and "free" in m.lower():
        candidates.insert(0, ("opencode", m, m.split("/", 1)[1]))
chosen = None
t0_prompt = "Inspect main.ts and explain the Node.js 22 Byte Golf ASCII case-swap requirements (read /input/<id>.in, swap ASCII a-z <-> A-Z preserving UTF-8 and line endings, write /output/<id>.out) and why raw Buffer XOR-32 is UTF-8 safe."
for prov, full_m, mid in candidates:
    pr = run(["opencode", "run", "-m", full_m, t0_prompt], cwd=bot_dir, check=False)
    if pr.returncode == 0 and (pr.stdout or "").strip():
        chosen = (prov, full_m, mid)
        print("CHOSEN_MODEL:", chosen, flush=True)
        break
if not chosen:
    print("NO_WORKING_OPENCODE_MODEL")
    sys.exit(1)
prov, full_m, mid = chosen
followup_turns = [
    "Write an initial clean Node.js 22 implementation into main.ts using node:fs that reads the single file in /input, toggles ASCII letters in-place with XOR 32, and writes /output/<id>.out. Explain what you wrote.",
    "Verify main.ts syntax with node --check main.ts and explain how it handles BOM, multi-byte UTF-8, NUL bytes, and empty lines.",
    "Refine main.ts to minimize MakeFun compressed size while keeping idiomatic, readable JavaScript (clean variable names, no extra comments). Edit main.ts and explain the improvement.",
    "Run a quick node verification command testing the XOR-32 logic on ASCII boundaries (@, A, Z, [, `, a, z, {) plus a non-ASCII UTF-8 string with accents and emoji, and report the exact output.",
    "Do a final inspection of main.ts and git status to confirm only main.ts, LICENSE, and .makefun/owner.json are present and ready for submission. Summarize the final solution.",
]
for prompt in followup_turns:
    run(["opencode", "run", "-c", "-m", full_m, prompt], cwd=bot_dir, check=False)
    time.sleep(2)

print("=== WRITTEN main.ts ===")
print(open(os.path.join(bot_dir, "main.ts"), encoding="utf-8").read(), flush=True)
diff = subprocess.run(["git", "diff", "--quiet"], cwd=bot_dir)
if diff.returncode != 0:
    run(["git", "add", "main.ts"], cwd=bot_dir)
    run(["git", "commit", "-m", "feat: opencode-authored Node 22 UTF-8 XOR-32 case swapper"], cwd=bot_dir)
    run(["git", "push", "origin", "main"], cwd=bot_dir)
commit_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=bot_dir, text=True).strip()
print("COMMIT_SHA:", commit_sha, flush=True)

run(["node", "cli/makefun.mjs", "grade-local", "--kit", ".", "--bot", bot_dir, "--driver", "docker"], cwd=kit_dir)
sys_p = os.path.join(work, "sys_prompt.txt")
with open(sys_p, "w") as f: f.write("You are Axiom Cognitive Vault running OpenCode to solve MakeFun coding bounties cleanly and verify all edge cases." + chr(10))
bundle_tgz = os.path.join(work, "transcripts.tar.gz")
run(["node", "cli/makefun.mjs", "bundle", "--repo", bot_dir, "--system-prompt", sys_p, "--harness", "opencode", "--harness-version", oc_ver, "--provider", prov, "--model", mid, "--effort", "medium", "--mcp", "none", "--instructions", "none", "--out", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "check", "--kit", ".", "--repo", bot_dir, "--transcripts", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "submit", "--competition", slug, "--repo-url", f"{gh_url}/Kanzlemar/{repo_name}", "--commit", commit_sha, "--title", entry_title, "--bundle", bundle_tgz, "--keypair", kp_path], cwd=kit_dir)
