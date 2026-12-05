"""Autosave the private brain vault (hephzibah-brain-temp) after every Claude reply.

Run by the Stop / PreCompact / SessionEnd hooks in .claude/settings.json. Never touches the
upwork-os repo itself (that one is public: code is committed by hand, never automatically).

Steps: commit anything changed in the vault, pull --rebase, push if ahead. Every failure is
logged to logs/vault_autosave.log and swallowed, so a hook can never break a session.
Usage: python scripts/vault_autosave.py [reason]
"""
import datetime, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VAULT = os.path.join(ROOT, "hephzibah-brain-temp")
LOG = os.path.join(ROOT, "logs", "vault_autosave.log")


def git(*a, timeout=60):
    return subprocess.run(["git", "-C", VAULT, *a], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def log(msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    except OSError:
        pass


def main(reason):
    if not os.path.isdir(os.path.join(VAULT, ".git")):
        return
    if git("rev-parse", "-q", "--verify", "REBASE_HEAD").returncode == 0 or \
       os.path.isdir(os.path.join(VAULT, ".git", "rebase-merge")):
        log("skip: a rebase is in progress, fix it by hand"); return
    if git("status", "--porcelain").stdout.strip():
        git("add", "-A")
        r = git("commit", "-q", "-m", f"auto: vault autosave ({reason}) {datetime.datetime.now():%Y-%m-%d %H:%M}")
        log(f"commit ({reason}): {'ok' if r.returncode == 0 else r.stderr.strip()[:200]}")
    r = git("pull", "--rebase", "-q", "origin", "main", timeout=90)
    if r.returncode:
        git("rebase", "--abort")
        log(f"pull failed, kept local commits: {r.stderr.strip()[:200]}"); return
    if git("rev-list", "--count", "origin/main..HEAD").stdout.strip() not in ("", "0"):
        r = git("push", "-q", "origin", "HEAD:main", timeout=90)
        log(f"push: {'ok' if r.returncode == 0 else r.stderr.strip()[:200]}")


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "manual")
    except Exception as e:  # a hook must never fail the session
        log(f"error: {e!r}")
    sys.exit(0)
