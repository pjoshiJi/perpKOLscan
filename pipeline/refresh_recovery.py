#!/usr/bin/env python3
"""Supervision and independent recovery for the GitHub Actions refresh chain."""
import base64
import faulthandler
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

import actions_loop as a

WATCHDOG = "refresh-watchdog.yml"
MONITOR = "refresh-monitor.yml"
STALE_SECONDS = 25 * 60
STARTUP_GRACE = 20 * 60
CYCLE_LIMIT = 9 * 60
IDLE_LIMIT = 10 * 60


def timestamp(value):
    if not value:
        return 0.0
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def write_json(path, value):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value))
    os.replace(tmp, path)


def descendants(root_pid, known=None):
    parents = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                text = (entry / "stat").read_text()
                rest = text[text.rfind(")") + 2:].split()
                parents[int(entry.name)] = int(rest[1])
            except (OSError, ValueError, IndexError):
                pass
    found = set(known or ())
    found.add(root_pid)
    changed = True
    while changed:
        changed = False
        for pid, parent in parents.items():
            if parent in found and pid not in found:
                found.add(pid)
                changed = True
    return found


def send(pids, sig):
    for pid in pids:
        try:
            os.kill(pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def exists(pid):
    try:
        text = Path(f"/proc/{pid}/stat").read_text()
        return text[text.rfind(")") + 2:].split()[0] != "Z"
    except OSError:
        return False


def stop_tree(proc, known):
    known = descendants(proc.pid, {p for p in known if exists(p)})
    try:
        os.kill(proc.pid, signal.SIGUSR1)
        time.sleep(0.5)
    except ProcessLookupError:
        pass
    if proc.poll() is None:
        send([proc.pid], signal.SIGTERM)
        end = time.monotonic() + 12
        while time.monotonic() < end and proc.poll() is None:
            known = descendants(proc.pid, {p for p in known if exists(p)})
            time.sleep(0.25)
    known = descendants(proc.pid, {p for p in known if exists(p)})
    send([p for p in known if exists(p)], signal.SIGKILL)
    proc.wait(timeout=10)


def restore_interrupted_state(directory):
    marker = Path(directory) / "backup.json"
    if not marker.exists():
        return
    info = json.loads(marker.read_text())
    if not info:
        return
    backup = Path(info["backup"])
    data = Path(info["data"])
    state = a.ROOT / "pipeline" / "state"
    if backup.exists():
        if state.exists():
            shutil.rmtree(state)
        shutil.copytree(backup, state)
    elif info.get("state_missing") and state.exists():
        shutil.rmtree(state)
    if data.exists():
        saved = {
            p.relative_to(data).as_posix(): p.read_bytes()
            for p in data.rglob("*") if p.is_file()
        }
        a.restore(saved, move_to=a.scratch())
    marker.unlink()
    a.log("Restored last-good data and state after stopping the refresh loop")


def supervise():
    directory = tempfile.mkdtemp(prefix="perpkolscan-supervisor-")
    heartbeat = Path(directory) / "heartbeat.json"
    env = os.environ.copy()
    env["PERPKOL_SUPERVISOR_DIR"] = directory
    write_json(heartbeat, {"deadline": time.time() + IDLE_LIMIT, "phase": "starting"})
    started = float(os.environ.get("JOB_STARTED_AT") or time.time())
    absolute = started + 335 * 60
    proc = subprocess.Popen(
        [sys.executable, str(Path(__file__).with_name("actions_loop.py")), "loop-child"],
        cwd=a.ROOT, env=env, start_new_session=True,
    )
    known = {proc.pid}
    cancelled = False

    def cancel(signum, frame):
        nonlocal cancelled
        cancelled = True

    previous = {
        sig: signal.signal(sig, cancel)
        for sig in (signal.SIGTERM, signal.SIGINT)
    }
    result = 1
    try:
        tracked_at = 0.0
        while proc.poll() is None:
            now = time.time()
            if now - tracked_at >= 5:
                known = descendants(proc.pid, {pid for pid in known if pid == proc.pid or exists(pid)})
                tracked_at = now
            try:
                beat = json.loads(heartbeat.read_text())
            except (OSError, ValueError):
                beat = {"deadline": absolute, "phase": "unknown"}
            if cancelled or now > beat["deadline"] or now > absolute:
                reason = "cancelled" if cancelled else f"timed out during {beat['phase']}"
                a.log(f"Stopping refresh loop: {reason}")
                print(f"::warning title=Refresh supervision::{reason}", flush=True)
                stop_tree(proc, known)
                break
            time.sleep(1)
        if cancelled:
            result = 130
        else:
            result = proc.returncode if proc.returncode is not None else 1
            if result:
                a.log(f"Refresh loop exited with {result}; the handoff job will start a fresh run")
    finally:
        # Clean up any child processes left by an abruptly terminated loop.
        remaining = {p for p in descendants(proc.pid, {p for p in known if exists(p)}) if exists(p)}
        if remaining:
            send(remaining, signal.SIGKILL)
        try:
            restore_interrupted_state(directory)
        finally:
            shutil.rmtree(directory, ignore_errors=True)
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    return result


def workflow_runs(workflow):
    active = {}
    for status in ("in_progress", "queued", "pending", "waiting", "requested"):
        data = a.api("GET", f"actions/workflows/{workflow}/runs?status={status}&per_page=100")
        for run in data.get("workflow_runs", []):
            if run.get("status") != "completed":
                active[str(run["id"])] = run
    return list(active.values())


def enabled(workflow):
    return a.api("GET", f"actions/workflows/{workflow}").get("state") == "active"


def remote_health():
    content = a.api("GET", "contents/data/health.json?ref=main")
    return json.loads(base64.b64decode(content["content"]).decode())


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def job_log(job_id):
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    req = urllib.request.Request(
        f"{base}/repos/{repo}/actions/jobs/{job_id}/logs",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "User-Agent": "perpKOLscan-actions"},
    )
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=20) as resp:
            return resp.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            raise
        location = e.headers.get("Location")
    if not location or not location.startswith("https://"):
        raise RuntimeError("No log download location")
    with urllib.request.urlopen(location, timeout=20) as resp:
        return resp.read().decode(errors="replace")


def report_diagnostics(run):
    """Expose the last refresh events without changing published data."""
    lines = []
    try:
        jobs = a.api("GET", f"actions/runs/{run['id']}/jobs?per_page=100").get("jobs", [])
        for job in jobs:
            a.log(f"Run {run['id']} job {job.get('name')}: {job.get('status')} {job.get('conclusion')}")
            if job.get("name") != "refresh":
                continue
            try:
                content = job_log(job["id"])
            except Exception as e:
                a.log(f"Logs for run {run['id']} unavailable: {type(e).__name__}")
                continue
            for line in content.splitlines():
                if any(k in line for k in (
                    "[202", "=== perpKOLscan", "[day0-ws]", "[connections]", "[sync]",
                    "[rescan]", "Traceback", "Error", "Timeout", "##[error]", "File \"",
                )) and "DEP0040" not in line and "DEP0169" not in line:
                    if a.SECRET_PATTERNS and any(p.search(line.encode()) for p in a.SECRET_PATTERNS):
                        continue
                    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
                    if token:
                        line = line.replace(token, "[redacted]")
                    lines.append(line[:500])
    except Exception as e:
        a.log(f"Could not collect diagnostics: {e}")
        return
    tail = lines[-24:]
    for line in tail:
        print(line, flush=True)
    if tail:
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a") as f:
                f.write(f"### Last events from refresh run {run['id']}\n\n")
                for line in tail:
                    f.write("    " + line + "\n")
        # Annotations are readable on public repositories even without log access.
        for chunk_start in range(0, len(tail), 8):
            chunk = "\n".join(tail[chunk_start:chunk_start + 8])[:3000]
            escaped = chunk.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::warning title=Refresh run {run['id']} diagnostics::{escaped}", flush=True)


def cancel_run(run):
    rid = run["id"]

    def completed():
        return a.api("GET", f"actions/runs/{rid}").get("status") == "completed"

    if completed():
        return True
    for force in (False, True):
        suffix = "force-cancel" if force else "cancel"
        try:
            a.api("POST", f"actions/runs/{rid}/{suffix}")
            a.log(f"Requested {suffix} for run {rid}")
        except Exception as e:
            a.log(f"Could not {suffix} run {rid}: {e}")
        for _ in range(12):
            try:
                if completed():
                    a.log(f"Run {rid} stopped")
                    return True
            except Exception as e:
                a.log(f"Could not check cancellation of run {rid}: {e}")
            time.sleep(5)
    a.log(f"Run {rid} has not stopped; not starting another run yet")
    return False


def live_health():
    url = f"https://pjoshiji.github.io/perpKOLscan/data/health.json?t={int(time.time())}"
    req = urllib.request.Request(url, headers={"User-Agent": "perpKOLscan-actions", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)


def check_pages(health):
    try:
        runs = a.api("GET", "actions/workflows/pages.yml/runs?per_page=5").get("workflow_runs", [])
        now = time.time()
        active = [r for r in runs if r.get("status") != "completed"]
        if active:
            stuck = [r for r in active if now - timestamp(r.get("created_at")) > 20 * 60]
            if not stuck:
                return
            for r in stuck:
                if not cancel_run(r):
                    return
        try:
            live = live_health()
        except Exception as e:
            a.log(f"Could not read live site: {e}")
            live = {}
        committed = timestamp(health.get("last_success_at"))
        published = timestamp(live.get("last_success_at"))
        if committed > published and now - committed > 8 * 60:
            # Avoid repeated deployments if the latest attempt is recent.
            if runs and now - timestamp(runs[0].get("created_at")) < 8 * 60:
                return
            a.log("Live site is behind committed data; redeploying the last good data")
            a.dispatch("pages.yml")
    except Exception as e:
        a.log(f"Could not verify Pages: {e}")


def ensure_monitor(exclude=None):
    try:
        if not enabled(MONITOR):
            return
        runs = [r for r in workflow_runs(MONITOR) if str(r["id"]) != str(exclude or "")]
        now = time.time()
        for r in runs:
            if now - timestamp(r.get("created_at")) > 360 * 60:
                a.log(f"Monitor run {r['id']} exceeded its maximum duration")
                if not cancel_run(r):
                    return
        runs = [r for r in workflow_runs(MONITOR) if str(r["id"]) != str(exclude or "")] if runs else []
        if not runs:
            a.dispatch(MONITOR)
    except Exception as e:
        a.log(f"Could not ensure continuous monitor is running: {e}")


def created(run):
    return timestamp(run.get("created_at"))


def started(run):
    return timestamp(run.get("run_started_at") or run.get("created_at"))


def watchdog():
    if not a.retry(lambda: enabled(a.WORKFLOW), attempts=3):
        a.log("Refresh workflow is disabled; nothing to do")
        return

    ensure_monitor()
    active = a.retry(a.active_runs, attempts=3)
    health = a.retry(remote_health, attempts=3)
    now = time.time()

    if not active:
        a.log("No active refresh chain found; starting one")
        a.dispatch(a.WORKFLOW, {"scan_limit": "1600"})
        return

    ids = ", ".join(f"{r['id']} ({r['status']})" for r in active)
    last = timestamp(health.get("last_success_at"))
    age = now - last
    a.log(f"Refresh chain: {ids}; last successful data {health.get('last_success_at')} ({age / 60:.1f} min ago)")
    if age < STALE_SECONDS:
        check_pages(health)
        return

    running = [r for r in active if r["status"] == "in_progress"]
    waiting = [r for r in active if r["status"] != "in_progress"]

    # Give a newly started or newly queued replacement time to publish.
    young_running = [r for r in running if now - started(r) < STARTUP_GRACE]
    young_waiting = sorted(
        [r for r in waiting if now - created(r) < STALE_SECONDS],
        key=created, reverse=True,
    )
    if young_running:
        a.log(f"Run {young_running[0]['id']} started recently; allowing startup time")
        return
    if not running and young_waiting:
        a.log("A recent replacement is queued; allowing startup time")
        return

    replacement = young_waiting[0] if young_waiting else None
    stale = [r for r in active if replacement is None or r["id"] != replacement["id"]]

    # Recheck immediately before cancelling in case a refresh just finished.
    latest = a.retry(remote_health, attempts=3)
    if time.time() - timestamp(latest.get("last_success_at")) < STALE_SECONDS:
        a.log("Data was refreshed during the check; leaving the chain running")
        return

    for run in stale:
        a.log(f"Cancelling stale refresh run {run['id']}")
        if not cancel_run(run):
            raise RuntimeError("Stale run did not stop; refusing to start a parallel refresh")

    remaining = a.retry(a.active_runs, attempts=3)
    if remaining:
        a.log("Replacement is already queued: " + ", ".join(str(r["id"]) for r in remaining))
    else:
        a.log("Starting one fresh refresh run")
        a.dispatch(a.WORKFLOW, {"scan_limit": "1600"})

    time.sleep(5)
    for run in stale:
        report_diagnostics(run)


def monitor():
    start = float(os.environ.get("JOB_STARTED_AT") or time.time())
    checks = 0
    initial = a.code_signature()
    while time.time() - start < 5 * 3600:
        time.sleep(10 * 60)
        checks += 1
        try:
            if not enabled(WATCHDOG):
                a.log("Watchdog is disabled; stopping monitor")
                return
            # All checks run in one serialized watchdog workflow.
            a.retry(lambda: a.dispatch(WATCHDOG), attempts=3)
        except Exception as e:
            a.log(f"Monitor could not start watchdog: {e}")
        try:
            remote = a.fetch_remote()
            if a.code_signature(remote) != initial:
                a.log("Pipeline code changed; restarting monitor")
                return
        except Exception as e:
            a.log(f"Monitor could not check for code updates: {e}")
    a.log(f"Monitor finished after {checks} checks")


def monitor_handoff():
    if not a.retry(lambda: enabled(MONITOR), attempts=3):
        return
    if not a.retry(lambda: enabled(WATCHDOG), attempts=3):
        return
    current = str(os.environ.get("GITHUB_RUN_ID", ""))
    if os.environ.get("MONITOR_RESULT") != "success":
        time.sleep(60)
    for attempt in range(5):
        try:
            others = [r for r in workflow_runs(MONITOR) if str(r["id"]) != current]
            if others:
                a.log("Another monitor run is already queued")
                return
            a.dispatch(MONITOR)
            return
        except Exception as e:
            a.log(f"Monitor handoff attempt {attempt + 1}/5 failed: {e}")
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("Could not hand over monitor")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "supervise":
        sys.exit(supervise())
    try:
        {"watchdog": watchdog, "monitor": monitor, "monitor-handoff": monitor_handoff}[mode]()
    except KeyboardInterrupt:
        sys.exit(130)
