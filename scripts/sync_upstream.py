#!/usr/bin/env python3
"""Bring upstream VoltaXceed changes into this fork, without the parts the fork does not carry.

  sync_upstream.py            dry run: fetch, merge and prune in a separate folder, print a report, change nothing
  sync_upstream.py apply      the same, then ask, then commit the result on a sync/<date>-<commit> branch
  sync_upstream.py test       build that branch and run its tests in a sandbox without network (--host: no CUDA)
  sync_upstream.py push       ask, then fast-forward the fork branch to it and push to origin; needs a passed full test
  sync_upstream.py clean      remove the work folder (branches stay)

Lists: fork/prune.txt (paths to drop), fork/ours.txt (files where our version wins).
The work folder is build-sync/. Your checkout is not touched until "push". Nothing is ever pushed to upstream.
"""
import argparse, datetime, fnmatch, json, os, re, shutil, subprocess, sys
from pathlib import Path

UPSTREAM_URL = "https://github.com/wjsghk7664/VoltaXceed"
UPSTREAM = "upstream/main"


def run(*cmd, cwd=None, ok=(0,)):
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if ok is not None and r.returncode not in ok:
        sys.exit(f"failed: {' '.join(map(str, cmd))}\n{r.stdout}{r.stderr}".rstrip())
    return r


ROOT = Path(run("git", "rev-parse", "--show-toplevel", cwd=Path(__file__).resolve().parent).stdout.strip())
WORK = ROOT / "build-sync"
TREE, BUILD = WORK / "src", WORK / "build"
STATE = WORK / "state.json"


def git(*a, cwd=ROOT, ok=(0,)):
    return run("git", *a, cwd=cwd, ok=ok).stdout.strip()


def paths(*a, cwd=ROOT):
    return [p for p in run("git", *a, "-z", cwd=cwd).stdout.split("\0") if p]


def patterns(name):
    lines = (ROOT / "fork" / name).read_text().splitlines()
    return [s for s in (l.strip() for l in lines) if s and not s.startswith("#")]


def matches(path, pats):
    return any(path.startswith(p[:-2]) if p.endswith("/**") else fnmatch.fnmatchcase(path, p) for p in pats)


def area(path):
    d = path.split("/")[:-1]
    return "/".join(d[:2]) or "(top level)"


def show(title, items, limit=25):
    print(f"\n{title}: {len(items)}")
    for x in items[:limit]:
        print("  " + x)
    if len(items) > limit:
        print(f"  ... and {len(items) - limit} more")


def ask(question, word):
    if not sys.stdin.isatty():
        sys.exit("Stopped: this step needs a person at a terminal to confirm.")
    if input(f"\n{question} Type '{word}' to continue: ").strip() != word:
        sys.exit("Stopped. Nothing was changed.")


def load():
    if not STATE.exists():
        sys.exit("No sync in progress. Run 'sync_upstream.py apply' first.")
    return json.loads(STATE.read_text())


def clean():
    if TREE.exists():
        git("worktree", "remove", "--force", str(TREE), ok=None)
    if WORK.exists():
        shutil.rmtree(WORK)
    git("worktree", "prune")


def broken_includes():
    """Quoted includes that name a file which is not in the merged tree."""
    files = set(paths("ls-files", cwd=TREE))
    out = []
    for f in sorted(files):
        if not f.startswith(("src/", "tests/")) or not f.endswith((".h", ".hpp", ".cuh", ".cu", ".cpp")):
            continue
        for m in re.finditer(r'^\s*#\s*include\s+"([^"]+)"', (TREE / f).read_text(errors="replace"), re.M):
            roots = [os.path.dirname(f), "src", "src/arch/portable", "third_party", "tests"]
            if not any(os.path.normpath(os.path.join(r, m[1])) in files for r in roots):
                out.append(f"{f}: {m[1]}")
    return out


def prepare(base):
    """Merge and prune in the work folder. Returns (conflicts, undecided), or None when there is nothing to do."""
    if "upstream" not in git("remote").split():
        git("remote", "add", "upstream", UPSTREAM_URL)
    git("fetch", "-q", "upstream", "main")
    if git("rev-list", "--count", f"{base}..{UPSTREAM}") == "0":
        print("Already up to date with upstream.")
        return None
    if STATE.exists() and not load().get("pushed"):
        sys.exit(f"Branch {load()['branch']} has not been pushed yet. Finish it, or run 'clean' first.")
    prune, ours = patterns("prune.txt"), patterns("ours.txt")
    clean()
    WORK.mkdir()
    git("worktree", "add", "-q", "--detach", str(TREE), base)
    old = git("merge-base", base, UPSTREAM)
    print(f"Fork branch: {base} {git('rev-parse', '--short', base)}\nUpstream:    {git('log', '-1', '--format=%h %ad %s', '--date=short', UPSTREAM)}")
    show("New upstream commits", git("log", "--no-merges", "--format=%h %ad %s", "--date=short", f"{base}..{UPSTREAM}").splitlines(), 40)

    m = run("git", "merge", "--no-commit", "--no-ff", UPSTREAM, cwd=TREE, ok=None)
    if not (Path(git("rev-parse", "--absolute-git-dir", cwd=TREE)) / "MERGE_HEAD").exists():
        sys.exit(f"The merge did not start:\n{m.stdout}{m.stderr}")
    present = set(paths("ls-files", cwd=TREE)) | set(paths("diff", "--name-only", "--diff-filter=U", cwd=TREE))
    changed = set(paths("diff", "--name-only", old, UPSTREAM))
    for f in sorted(present):
        if matches(f, prune):
            git("rm", "-q", "-f", "--ignore-unmatch", "--", f, cwd=TREE)
        elif f in ours and f in changed:
            git("checkout", base, "--", f, cwd=TREE)
    conflicts = sorted(set(paths("diff", "--name-only", "--diff-filter=U", cwd=TREE)))
    before = set(paths("ls-tree", "-r", "--name-only", base))
    after = set(paths("ls-files", cwd=TREE))
    known = {area(f) for f in before}
    added = sorted(after - before)
    undecided = [f for f in added if area(f) not in known]

    show("Dropped by fork/prune.txt (changed upstream)", sorted(f for f in changed if matches(f, prune)))
    show("Changed upstream, our version kept (fork/ours.txt)", sorted(f for f in changed if f in ours))
    show("Kept files with changes", sorted(f for f in before & after & changed if f not in ours))
    show("New files in folders we already have", [f for f in added if f not in undecided])
    show("Deleted by the merge", sorted(before - after))
    show("NEEDS A DECISION: new files in new folders", undecided)
    show("CONFLICTS to resolve by hand", conflicts)
    show("Includes of files that are gone", broken_includes())
    print("\nTotal change to the fork: " + (git("diff", "--cached", "--shortstat", base, cwd=TREE) or "none"))
    print(f"Full diff: git -C {TREE} diff --cached {base}")
    return conflicts, undecided


def cmd_apply(a):
    r = prepare(a.base)
    if r is None:
        return
    conflicts, undecided = r
    if undecided and not a.accept_new:
        sys.exit("\nStopped. Add the undecided paths to fork/prune.txt and commit that, or use --accept-new to keep them.")
    up = git("rev-parse", "--short", UPSTREAM)
    branch = name = f"sync/{datetime.date.today():%Y%m%d}-{up}"
    n = 1
    while run("git", "rev-parse", "-q", "--verify", f"refs/heads/{branch}", cwd=ROOT, ok=None).returncode == 0:
        n += 1
        branch = f"{name}-{n}"
    ask(f"Create branch {branch} with this result?", "yes")
    # Not "checkout -b": that would drop the merge state, and the result would be a plain commit without upstream as parent.
    git("branch", branch, a.base)
    git("symbolic-ref", "HEAD", f"refs/heads/{branch}", cwd=TREE)
    STATE.write_text(json.dumps({"branch": branch, "base": a.base, "upstream": git("rev-parse", UPSTREAM)}))
    if conflicts:
        sys.exit(f"Branch {branch} has conflicts. Resolve them in {TREE}, commit there, then run 'test'.")
    git("commit", "-q", "-m", f"Sync upstream VoltaXceed {up}\n\nPruned with fork/prune.txt.", cwd=TREE)
    print(f"Committed on {branch}. Next: sync_upstream.py test")


def ready():
    """State and commit of the sync branch; stops when the work folder has uncommitted changes."""
    s = load()
    if git("status", "--porcelain", cwd=TREE):
        sys.exit(f"{TREE} has uncommitted changes or conflicts. Commit them first.")
    if git("branch", "--show-current", cwd=TREE) != s["branch"]:
        sys.exit(f"{TREE} is not on {s['branch']}.")
    head = git("rev-parse", "HEAD", cwd=TREE)
    if run("git", "merge-base", "--is-ancestor", s["upstream"], head, cwd=ROOT, ok=(0, 1)).returncode:
        sys.exit(f"{s['branch']} does not contain the upstream merge. Run 'clean' and 'apply' again.")
    return s, head


def cmd_test(a):
    s, head = ready()
    build = BUILD / ("host" if a.host else "cuda")
    build.mkdir(parents=True, exist_ok=True)
    # Upstream code runs here: no network, home hidden, only the build folder is writable.
    box = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", "/run",
           "--tmpfs", str(Path.home()), "--ro-bind", str(TREE), str(TREE), "--bind", str(build), str(build),
           "--unshare-all", "--die-with-parent", "--new-session", "--chdir", str(build), "--"]
    conf = ["cmake", "-S", str(TREE), "-B", str(build), f"-DVX_CUDA={'OFF' if a.host else 'ON'}",
            "-DVX_ALLOW_UNSUPPORTED_COMPILER=ON", f"-DVX_GIT_SHA={head[:12]}"]
    for step in (conf, ["cmake", "--build", str(build), "-j", str(a.jobs)],
                 ["ctest", "--test-dir", str(build), "--output-on-failure", "--no-tests=error"]):
        print("\n$ " + " ".join(step), flush=True)
        if subprocess.run(box + step).returncode:
            sys.exit("\nFAILED. The branch cannot be pushed with this script until the test passes.")
    if a.host:
        print("\nHost tests passed. 'push' still needs a full test with CUDA.")
        return
    s["tested"] = head
    STATE.write_text(json.dumps(s))
    print("\nBuild and tests passed. They do not measure speed or answer quality: run the benchmark before you push.")


def cmd_push(a):
    s, head = ready()
    if s.get("tested") != head:
        sys.exit("This commit has not passed a full 'test' yet.")
    base = s["base"]
    if run("git", "merge-base", "--is-ancestor", base, head, cwd=ROOT, ok=(0, 1)).returncode:
        sys.exit(f"{base} has moved since the sync. Merge it into {s['branch']} and test again.")
    print(git("diff", "--shortstat", base, head) + f"\norigin: {git('remote', 'get-url', '--push', 'origin')}")
    ask(f"Move {base} to {head[:9]} and push it to origin?", "push")
    git("push", "origin", f"{head}:refs/heads/{base}")
    s["pushed"] = True
    STATE.write_text(json.dumps(s))
    print(f"Pushed. Now moving your local {base}.")
    here = next((w[9:].split("\n")[0] for w in git("worktree", "list", "--porcelain").split("\n\n")
                 if f"branch refs/heads/{base}" in w.splitlines()), None)
    if here:
        git("merge", "-q", "--ff-only", head, cwd=here)
    else:
        git("branch", "-f", base, head)
    print("Done. 'clean' removes the work folder.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", nargs="?", default="plan", choices=["plan", "apply", "test", "push", "clean"])
    p.add_argument("--base", default="rtx5070ti", help="fork branch (default: rtx5070ti)")
    p.add_argument("--accept-new", action="store_true", help="apply: keep new files in folders the fork does not have yet")
    p.add_argument("--host", action="store_true", help="test: quick check without CUDA")
    p.add_argument("--jobs", type=int, default=6, help="test: parallel compile jobs (default: 6)")
    a = p.parse_args()
    if a.command == "plan":
        if prepare(a.base) is not None:
            print("\nDry run only: your branch and checkout are unchanged. 'apply' repeats this and asks before it commits.")
    elif a.command == "clean":
        clean()
    else:
        {"apply": cmd_apply, "test": cmd_test, "push": cmd_push}[a.command](a)


if __name__ == "__main__":
    main()
