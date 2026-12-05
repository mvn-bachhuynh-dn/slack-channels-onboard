#!/usr/bin/env bash
# ============================================================================
# Set AC — wake Slack threads the stall detector found.
#
# Problem: a Slack thread's agent can stop halfway (a turn ends right after
# auto-compaction, a tool call never answered, a "not finished" message and then
# silence) and nothing wakes it; the owner has to notice and ask. A cron cannot
# message a live channel session and the gateway drops bot messages, so the
# wake-up has to come from inside the gateway.
#
# Fix: the app's stall detector (backend/stall_watch.py, cron entry
# `backend/stall_watch.py:run`, zero tokens) finds the stalled threads. In its
# `resume` mode (file ~/.kiro/crew/stall-watch.mode) it appends them to
# ~/.kiro/crew/resume-requests.json. kiro_crew/_kc_resume_requests.py polls
# that file every 30 s and re-enters each thread through Set AA's
# _route_resume (a synthetic [auto-resume] message from the owner, through
# events._route_message and every gate). Limits: 1 wake per thread per hour,
# 3 per day, 3 threads per pass, nothing for a backend failure.
# Per request (written by the app's auto-continue): 'text' (starts with [auto-resume]) replaces the fixed prompt,
# 'cap' (1..10) replaces the 3/day cap for that thread; both optional, bad values
# fall back to the old behaviour.
#
# Optionally also runs Set AD's companion module (_kc_dispatch) if another set installs it.
# Needs Set AA (its _boot_inner starts the poller). Idempotent: this script only
# syncs the module; Set AA's own script carries the hook.
# Rollback: delete kiro_crew/_kc_resume_requests.py, set stall-watch.mode to dry
# (or delete it), restart.
# ============================================================================
set -euo pipefail
SITE=${KC_SITE_OVERRIDE:-}; [ -n "$SITE" ] || SITE=$(python3 -c "import pathlib; g=list(pathlib.Path.home().joinpath('.local/share/pipx/venvs/kirocrew/lib').glob('python*/site-packages/kiro_crew')); print(g[0] if g else '')")
[ -n "$SITE" ] || { echo "Set AC: venv not found — skipping"; exit 0; }
HERE="$(cd "$(dirname "$0")" && pwd)"
python3 - "$SITE" "$HERE/patch-src/kc_resume_requests.py" <<'PY'
import pathlib, py_compile, shutil, sys
site, src = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
if not (site / "acp/client_turn_control.py").exists():
    # Set AA does not apply to this release (it predates the file AA hooks), so there is
    # no poller hook for this module to plug into.
    print("Set AC: not applicable to the installed release (Set AA needs Kiro Crew 0.10.0 or later) — no-op")
    sys.exit(0)
mod = site / "_kc_resume_requests.py"
if not mod.exists() or mod.read_text() != src.read_text():
    shutil.copy2(src, mod)
    py_compile.compile(str(mod), doraise=True)
    print("Set AC: module _kc_resume_requests.py synced")
else:
    print("Set AC: module already current — no-op")
aa = site / "_kc_restart_resume.py"
if not aa.exists() or "_kc_resume_requests" not in aa.read_text():
    print("Set AC: Set AA module lacks the poller hook — run repatch-set-aa-restart-resume.sh first (it syncs the module)")
    sys.exit(1)
PY
