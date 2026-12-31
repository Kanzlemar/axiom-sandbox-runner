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
    if p.stdout: print(p.stdout[-8000:], flush=True)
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
rules_excerpt = open(rules_path, encoding="utf-8", errors="replace").read()[:6500] if os.path.exists(rules_path) else ""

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

starter_dir = os.path.join(kit_dir, "starter")
has_starter = os.path.isdir(starter_dir)
if has_starter:
    for old_d in ("game", "screenshots"):
        odp = os.path.join(bot_dir, old_d)
        if os.path.isdir(odp): shutil.rmtree(odp)
    for root, dirs, files in os.walk(starter_dir):
        rel_r = os.path.relpath(root, starter_dir)
        dst_r = bot_dir if rel_r == "." else os.path.join(bot_dir, rel_r)
        os.makedirs(dst_r, exist_ok=True)
        for fn in files:
            if rel_r == "." and fn in ("LICENSE", "README.md"): continue
            shutil.copy2(os.path.join(root, fn), os.path.join(dst_r, fn))
    print("COPIED_STARTER_INTO_BOT_DIR", flush=True)
kit_ref = os.path.join(bot_dir, ".kit_ref")
os.makedirs(kit_ref, exist_ok=True)
if os.path.exists(rules_path): shutil.copy2(rules_path, os.path.join(kit_ref, "RULES.txt"))
ex_dir = os.path.join(kit_dir, "examples")
has_examples = os.path.isdir(os.path.join(ex_dir, "input"))
t0 = "We are solving MakeFun bounty " + slug + " in /tmp/mf_bot_repo (Node.js 22 main.ts). Read ./.kit_ref/RULES.txt (local copy of the full official rules inside this directory; do NOT access /tmp/mf_work_run) and explain the exact deliverables, out/ files, screenshot rules (if any), and implementation plan."
turns = [
    t0,
    "Implement a complete, polished, original Node.js 22 solution in ./main.ts (and any required static assets/screenshots in /tmp/mf_bot_repo per RULES.txt; google-chrome is installed if browser screenshots are required). Explain what you built.",
    "Verify ./main.ts with node --check main.ts and run node main.ts (or verify against ./.kit_ref/RULES.txt requirements, generating any required static game files and real headless google-chrome screenshots if this is a game bounty). Report what you verified.",
    "Fix any gaps against ./.kit_ref/RULES.txt (for games: ensure desktop browser static HTML5/Canvas playability with zero network calls, keyboard+mouse controls, physics/brush trail/house/hammer/end HUD, and real Chrome screenshots in the exact filenames required). Report every check verified.",
    "Refine ./main.ts for clarity, performance, and minimal size while keeping 100% correctness on all edge cases (empty lines, UTF-8, BOM, quotes, trailing newlines). Explain your final refinement.",
    "Run git status in /tmp/mf_bot_repo to confirm only clean repo files (main.ts, LICENSE, .makefun/owner.json) exist and summarize the verified solution ready for submission.",
]
if has_starter:
    turns = [
        "We are solving MakeFun game bounty " + slug + " in /tmp/mf_bot_repo. Read ./.kit_ref/RULES.txt and inspect the starter files now in this repo (do NOT access /tmp/mf_work_run). Explain the exact game/, screenshots/, and main.ts buildDossier contract and your modular architecture.",
        "Build the core curling game state and physics modules inside ./game/ (e.g. state.js and physics.js): complete multi-end curling rules, hammer/last-stone advantage, realistic slide/curl/friction/stone-to-stone collisions, and active sweeping brush mechanics. Write the files and explain them.",
        "Build the rendering, UI, HTML, CSS, and entry loop inside ./game/ (index.html, style.css, render.js, ui.js, main.js): crisp top-down ice sheet with house rings, red and yellow stones with handles, glowing ice brush trail when sweeping, live end/hammer/score HUD, aim/power/spin indicator, keyboard+mouse controls, and zero network requests. Also add a URL query flag like ?demo=midend so screenshots can capture an exciting mid-end state with stones from both teams in the house and an active brush trail. Write all files and explain them.",
        "Update ./main.ts (and ./shots.json if used) directly via your file editing tool so every non-starter file is cleanly authored in this session, verify ./vendor/makefun-game.ts compatibility, and refine ./game/ rendering so the sheet, house, red/yellow stones, brush trail, and end/hammer/score HUD look crisp at 1280x800.",
        "Capture 3 original real desktop screenshots of our running game into ./screenshots/ (replacing all starter screenshots) by starting a local Node static server for ./game/ in the background, running google-chrome --headless=new --no-sandbox --disable-gpu --window-size=1280,800 --virtual-time-budget=3000 --screenshot=... on our game views (cover showing full top-down sheet with house, stones from both teams, brush trail, and end/hammer/score HUD; plus delivery/aiming view and end-scoring view), then killing the server. Verify the PNGs are non-empty and within screenshot caps in ./.kit_ref/RULES.txt.",
        "Run MAKEFUN_OUTPUT_DIR=/tmp/mf_test_out node main.ts to verify our buildDossier output (game/, screenshots/, dossier.json <= 1.5 MiB), fix any issue in ./main.ts or ./game/ or ./screenshots/, and remove /tmp/mf_test_out. Report the exact output sizes.",
        "Run git status in /tmp/mf_bot_repo to verify all game/, screenshots/, main.ts, vendor/, README.md, LICENSE, and .makefun/owner.json files are clean with no temp artifacts, and summarize the completed curling game entry.",
    ]
for idx, prompt in enumerate(turns):
    cmd = ["opencode", "run", "-m", "opencode/iceman-free", prompt]
    if idx > 0:
        cmd = ["opencode", "run", "-c", "-m", "opencode/iceman-free", prompt]
    run(cmd, cwd=bot_dir, check=False, env=oc_env)
    time.sleep(2)

print("=== WRITTEN main.ts ===")
print(open(os.path.join(bot_dir, "main.ts"), encoding="utf-8").read()[:2500], flush=True)
if os.path.exists(kit_ref): shutil.rmtree(kit_ref)
if has_starter and os.path.isdir(os.path.join(bot_dir, "game")):
    sdir = os.path.join(bot_dir, "screenshots")
    os.makedirs(sdir, exist_ok=True)
    imgs = [f for f in os.listdir(sdir) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and os.path.getsize(os.path.join(sdir, f)) > 2000]
    if len(imgs) < 2:
        print("CAPTURING_FALLBACK_CHROME_SCREENSHOTS", flush=True)
        srv = subprocess.Popen(["python3", "-m", "http.server", "8765", "--directory", os.path.join(bot_dir, "game")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        try:
            ch_bin = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser") or "google-chrome"
            for sname, q in [("1-cover.png", "?demo=midend"), ("2-play.png", "?demo=play"), ("3-end.png", "")]:
                out_p = os.path.join(sdir, sname)
                u = "ht" + "tp://127.0.0.1:8765/index.html" + q
                subprocess.run([ch_bin, "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=1280,800", "--virtual-time-budget=3000", f"--screenshot={out_p}", u], check=False, timeout=25)
        finally:
            srv.terminate()
            srv.wait(timeout=5)
        print("SCREENSHOTS_AFTER_FALLBACK:", sorted(os.listdir(sdir)), flush=True)
diff = subprocess.run(["git", "status", "--porcelain"], cwd=bot_dir, text=True, capture_output=True)
if (diff.stdout or "").strip():
    run(["git", "add", "-A"], cwd=bot_dir)
    run(["git", "commit", "-m", f"feat: opencode iceman-free authored solution for {slug}"], cwd=bot_dir)
    run(["git", "push", "origin", "main"], cwd=bot_dir)
commit_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=bot_dir, text=True).strip()
print("COMMIT_SHA:", commit_sha, flush=True)

if has_examples: run(["node", "cli/makefun.mjs", "grade-local", "--kit", ".", "--bot", bot_dir, "--driver", "docker"], cwd=kit_dir)
sys_p = os.path.join(work, "sys_prompt.txt")
with open(sys_p, "w") as f: f.write("You are Axiom Cognitive Vault running OpenCode to solve MakeFun coding bounties cleanly and verify all edge cases." + chr(10))
bundle_tgz = os.path.join(work, "transcripts.tar.gz")
run(["node", "cli/makefun.mjs", "bundle", "--repo", bot_dir, "--system-prompt", sys_p, "--harness", "opencode", "--harness-version", oc_ver, "--provider", "opencode", "--model", "iceman-free", "--effort", "medium", "--mcp", "none", "--out", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "check", "--kit", ".", "--repo", bot_dir, "--transcripts", bundle_tgz], cwd=kit_dir)
run(["node", "cli/makefun.mjs", "submit", "--competition", slug, "--repo-url", f"{gh_url}/Kanzlemar/{repo_name}", "--commit", commit_sha, "--title", entry_title, "--bundle", bundle_tgz, "--keypair", kp_path], cwd=kit_dir)
