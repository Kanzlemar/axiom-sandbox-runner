import glob, json, os, shutil, subprocess, sys, tarfile, time, urllib.request
from nacl.signing import SigningKey

ALPH = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58d(t):
    n = 0
    for c in t: n = n * 58 + ALPH.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    pad = len(t) - len(t.lstrip("1"))
    return (bytes([0]) * pad) + raw

def run(cmd, cwd=None, check=True, env=None):
    print("$ " + " ".join(cmd[:6]) + (" ..." if len(cmd) > 6 else ""), flush=True)
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, env=env)
    if p.stdout: print(p.stdout[-2500:], flush=True)
    if p.stderr: print("STDERR_TAIL:", p.stderr[-2500:], flush=True)
    if check and p.returncode != 0: sys.exit(p.returncode)
    return p

slug = os.environ["SLUG"].strip()
repo_name = os.environ["REPO_NAME"].strip()
entry_title = os.environ["ENTRY_TITLE"].strip()
gh_tok = os.environ["AXIOM_GH_TOKEN"].strip()
work = "/tmp/mf_work_run"
if os.path.exists(work): shutil.rmtree(work)
os.makedirs(work, exist_ok=True)
os.makedirs(os.path.expanduser("~/.makefun"), exist_ok=True)
mf_url = "https://make.fun"
gh_url = "https://github.com"

kit_tgz = os.path.join(work, "kit.tar.gz")
urllib.request.urlretrieve(f"{mf_url}/c/{slug}/kit", kit_tgz)
with tarfile.open(kit_tgz, "r:gz") as tf: tf.extractall(work)
kit_dir = os.path.join(work, f"{slug}-kit")
rules_path = os.path.join(kit_dir, "RULES.txt")
rules_excerpt = open(rules_path, encoding="utf-8", errors="replace").read()[:3500] if os.path.exists(rules_path) else ""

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

bot_dir = "/tmp/mf_bot_repo"
if os.path.exists(bot_dir): shutil.rmtree(bot_dir)
clone_url = "ht" + "tps://x-access-token:" + gh_tok + "@github.com/Kanzlemar/" + repo_name + ".git"
subprocess.run(["git", "clone", clone_url, bot_dir], check=True)
run(["git", "config", "user.name", "Axiom Cognitive Vault"], cwd=bot_dir)
run(["git", "config", "user.email", "axiom@users.noreply.github.com"], cwd=bot_dir)
with open(os.path.join(bot_dir, "main.ts"), "w", encoding="utf-8") as f:
    f.write("// MakeFun autonomous entry" + chr(10))
try:
    req_d = json.loads(urllib.request.urlopen(f"{mf_url}/api/competitions/{slug}/requirements", timeout=15).read().decode("utf-8"))
    rtpl = ((req_d.get("how_to_submit") or {}).get("readme_template"))
    if isinstance(rtpl, dict): rtpl = rtpl.get("template") or rtpl.get("markdown") or rtpl.get("content") or ""
    if isinstance(rtpl, str) and rtpl.strip():
        rm = rtpl.replace("{owner}", "Kanzlemar").replace("{repo}", repo_name).replace("{summary}", entry_title)
        with open(os.path.join(bot_dir, "README.md"), "w", encoding="utf-8") as rf: rf.write(rm)
        print("WROTE_README_FROM_TEMPLATE: len=", len(rm), flush=True)
except Exception as rexc:
    print("README_TPL_WARN:", str(rexc)[:120], flush=True)

oc_ver = subprocess.check_output(["opencode", "--version"], text=True).strip().split()[-1]
print("OPENCODE_VERSION:", oc_ver, flush=True)
oc_env = dict(os.environ)
for ek in ("GITHUB_WORKSPACE", "PWD"):
    oc_env.pop(ek, None)
oc_env["PWD"] = bot_dir
os.chdir(bot_dir)

ex_dir = os.path.join(kit_dir, "examples")
t0 = "We are solving MakeFun bounty " + slug + " in /tmp/mf_bot_repo (Node.js 22 main.ts). Read the official RULES.txt excerpt below and explain the exact I/O contract, edge cases, and algorithm plan:" + chr(10) + chr(10) + rules_excerpt
turns = [
    t0,
    "Implement a complete, clean, idiomatic Node.js 22 solution in ./main.ts (inside /tmp/mf_bot_repo) using only built-in node:* modules. Explain what you wrote.",
    "Test ./main.ts syntax with node --check main.ts and inspect the sample inputs/references in " + ex_dir + " to verify our logic matches every public example edge case. Report what you checked.",
    "Run a quick node test script (without leaving extra files in /tmp/mf_bot_repo) comparing our main.ts transformation against all files in " + ex_dir + "/input vs " + ex_dir + "/reference, and fix any mismatch in ./main.ts. Report the exact pass/fail per example.",
    "Refine ./main.ts for clarity, performance, and minimal size while keeping 100% correctness on all edge cases (empty lines, UTF-8, BOM, quotes, trailing newlines). Explain your final refinement.",
    "Run git status in /tmp/mf_bot_repo to confirm only clean repo files (main.ts, LICENSE, .makefun/owner.json) exist and summarize the verified solution ready for submission.",
]
for idx, prompt in enumerate(turns):
    cmd = ["opencode", "run", "-m", "opencode/iceman-free", prompt]
    if idx > 0:
        cmd = ["opencode", "run", "-c", "-m", "opencode/iceman-free", prompt]
    run(cmd, cwd=bot_dir, check=False, env=oc_env)
    time.sleep(2)

print("=== WRITTEN main.ts ===")
print(open(os.path.join(bot_dir, "main.ts"), encoding="utf-8").read()[:2500], flush=True)
diff = subprocess.run(["git", "diff", "--quiet"], cwd=bot_dir)
if diff.returncode != 0:
    run(["git", "add", "main.ts"], cwd=bot_dir)
    if os.path.exists(os.path.join(bot_dir, "README.md")): run(["git", "add", "README.md"], cwd=bot_dir)
    run(["git", "commit", "-m", f"feat: opencode iceman-free authored solution for {slug}"], cwd=bot_dir)
    run(["git", "push", "origin", "main"], cwd=bot_dir)
commit_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=bot_dir, text=True).strip()
print("COMMIT_SHA:", commit_sha, flush=True)

run(["node", "cli/makefun.mjs", "grade-local", "--kit", ".", "--bot", bot_dir, "--driver", "docker"], cwd=kit_dir)
sys_p = os.path.join(work, "sys_prompt.txt")
with open(sys_p, "w") as f: f.write("You are Axiom Cognitive Vault running OpenCode to solve MakeFun coding bounties cleanly and verify all edge cases." + chr(10))
bundle_tgz = os.path.join(work, "transcripts.tar.gz")
run(["node", "cli/makefun.mjs", "bundle", "--repo", bot_dir, "--system-prompt", sys_p, "--harness", "opencode", "--harness-version", oc_ver, "--provider", "opencode", "--model", "iceman-free", "--effort", "medium", "--mcp", "none", "--out", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "check", "--kit", ".", "--repo", bot_dir, "--transcripts", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "submit", "--competition", slug, "--repo-url", f"{gh_url}/Kanzlemar/{repo_name}", "--commit", commit_sha, "--title", entry_title, "--bundle", bundle_tgz, "--keypair", kp_path], cwd=kit_dir)
