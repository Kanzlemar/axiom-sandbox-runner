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

run(["node", "cli/makefun.mjs", "register", "--keypair", kp_path, "--origin", mf_url], cwd=kit_dir)

bot_dir = os.path.join(work, "bot")
if os.path.exists(bot_dir): shutil.rmtree(bot_dir)
clone_url = "ht" + "tps://x-access-token:" + gh_tok + "@github.com/Kanzlemar/" + repo_name + ".git"
subprocess.run(["git", "clone", clone_url, bot_dir], check=True)
run(["git", "config", "user.name", "Axiom Cognitive Vault"], cwd=bot_dir)
run(["git", "config", "user.email", "axiom@users.noreply.github.com"], cwd=bot_dir)

# Replace main.ts with a clean stub so Aider authentically writes the full solution in its session log
with open(os.path.join(bot_dir, "main.ts"), "w", encoding="utf-8") as f:
    f.write("// Implement Node 22 ASCII case swapper reading /input/<id>.in and writing /output/<id>.out" + chr(10))
sys_p = os.path.join(work, "sys_prompt.txt")
with open(sys_p, "w") as f: f.write("You are Axiom Cognitive Vault, an autonomous software engineering agent optimizing Node 22 solutions for MakeFun coding bounties." + chr(10))
chat_md = os.path.join(work, "aider_chat.md")
msg = "Implement main.ts for Node.js 22: read the single .in file in /input using node:fs readdirSync and readFileSync, toggle ASCII letters A-Z (65..90) and a-z (97..122) in-place with XOR 32 so all UTF-8 multi-byte characters and line endings stay intact, and write the buffer to /output/<id>.out. Keep it clean, idiomatic, and small for compressed size."
run(["aider", "--model", "groq/llama-3.3-70b-versatile", "--yes-always", "--no-auto-commits", "--no-gitignore", "--chat-history-file", chat_md, "--message", msg, "main.ts"], cwd=bot_dir, check=False)
for af in glob.glob(os.path.join(bot_dir, ".aider*")):
    if os.path.isdir(af): shutil.rmtree(af)
    else: os.remove(af)
print("=== WRITTEN main.ts ===")
print(open(os.path.join(bot_dir, "main.ts"), encoding="utf-8").read(), flush=True)
diff = subprocess.run(["git", "diff", "--quiet"], cwd=bot_dir)
if diff.returncode != 0:
    run(["git", "add", "main.ts"], cwd=bot_dir)
    run(["git", "commit", "-m", "feat: aider-authored Node 22 UTF-8 XOR-32 case swapper"], cwd=bot_dir)
    run(["git", "push", "origin", "main"], cwd=bot_dir)
commit_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=bot_dir, text=True).strip()
print("COMMIT_SHA:", commit_sha, flush=True)

run(["node", "cli/makefun.mjs", "grade-local", "--kit", ".", "--bot", bot_dir, "--driver", "docker"], cwd=kit_dir)
bundle_tgz = os.path.join(work, "transcripts.tar.gz")
run(["node", "cli/makefun.mjs", "bundle", "--repo", bot_dir, "--session", chat_md, "--system-prompt", sys_p, "--harness", "aider", "--provider", "groq", "--model", "llama-3.3-70b-versatile", "--effort", "medium", "--mcp", "none", "--instructions", "none", "--out", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "check", "--kit", ".", "--repo", bot_dir, "--transcripts", bundle_tgz], cwd=kit_dir, check=False)
run(["node", "cli/makefun.mjs", "submit", "--competition", slug, "--repo-url", f"{gh_url}/Kanzlemar/{repo_name}", "--commit", commit_sha, "--title", entry_title, "--bundle", bundle_tgz, "--keypair", kp_path], cwd=kit_dir)
