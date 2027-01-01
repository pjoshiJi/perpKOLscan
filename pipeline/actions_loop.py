#!/usr/bin/env python3
"""Continuous GitHub Actions refresh loop for perpKOLscan."""
import atexit
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTERVAL = 600
LOOP_SECONDS = 5 * 3600
CYCLE_ALLOWANCE = 12 * 60
PIPELINE_TIMEOUT = 7 * 60
IDLE_SUPERVISION = 10 * 60
FULL_CYCLE_SUPERVISION = 9 * 60
MAX_CONSECUTIVE_FAILURES = 2
WORKFLOW = "autonomous-refresh.yml"
NAME = "Prafull Joshi"
EMAIL = "373247635+pjoshiJi@users.noreply.github.com"

SECRET_PATTERNS = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(rb"\b\d{8,12}:[A-Za-z0-9_-]{35}\b"),
]
def log(message):
    stamp = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST")
    print(f"[{stamp}] {message}", flush=True)


def git(*args, input=None, check=True, env=None):
    merged = os.environ.copy()
    merged.update({
        "GIT_AUTHOR_NAME": NAME,
        "GIT_AUTHOR_EMAIL": EMAIL,
        "GIT_COMMITTER_NAME": NAME,
        "GIT_COMMITTER_EMAIL": EMAIL,
        "GIT_TERMINAL_PROMPT": "0",
    })
    if env:
        merged.update(env)
    p = subprocess.run(
        ["git", *args], cwd=ROOT, input=input, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, env=merged, timeout=90,
    )
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.decode(errors='replace').strip()}")
    return p


def out(*args, **kwargs):
    return git(*args, **kwargs).stdout.decode().strip()


def clean_env():
    env = os.environ.copy()
    for key in ("GH_TOKEN", "GITHUB_TOKEN"):
        env.pop(key, None)
    return env


def api(method, path, payload=None):
    repo = os.environ["GITHUB_REPOSITORY"]
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{base}/repos/{repo}/{path}", data=body, method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "perpKOLscan-actions",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
        return json.loads(data) if data else None


def retry(fn, attempts=4, delay=5):
    last = None
    for i in range(attempts):
        try:
            return fn()
        except (Exception,) as e:
            last = e
            log(f"Attempt {i + 1}/{attempts} failed: {e}")
            if i + 1 < attempts:
                time.sleep(delay * (i + 1))
    raise last


def active_runs():
    active = {}
    # A single recent listing normally sees the whole chain. Query active
    # states separately as well so older queued runs cannot be missed.
    for status in ("in_progress", "queued", "pending", "waiting", "requested"):
        data = api("GET", f"actions/workflows/{WORKFLOW}/runs?status={status}&per_page=100")
        for run in data.get("workflow_runs", []):
            if run.get("status") != "completed":
                active[str(run["id"])] = run
    return list(active.values())


def dispatch(workflow, inputs=None):
    info = api("GET", f"actions/workflows/{workflow}")
    if info.get("state") != "active":
        raise RuntimeError(f"Workflow {workflow} is not active")
    payload = {"ref": "main"}
    if inputs:
        payload["inputs"] = {k: str(v) for k, v in inputs.items()}
    api("POST", f"actions/workflows/{workflow}/dispatches", payload)
    log(f"Dispatched {workflow}")


def fetch_remote():
    shallow = out("rev-parse", "--is-shallow-repository") == "true"
    args = ["fetch", "--no-tags"]
    if shallow:
        args.append("--depth=1")
    args += ["origin", "+refs/heads/main:refs/remotes/origin/main"]
    retry(lambda: git(*args))
    return out("rev-parse", "refs/remotes/origin/main")


def published_paths():
    paths = ["README.md"]
    data = ROOT / "data"
    if data.exists():
        paths += [p.relative_to(ROOT).as_posix() for p in data.rglob("*") if p.is_file()]
    return sorted(set(paths))


def snapshot():
    return {
        p: (ROOT / p).read_bytes()
        for p in published_paths()
        if (ROOT / p).is_file()
    }


def progress(limit, phase):
    directory = os.environ.get("PERPKOL_SUPERVISOR_DIR")
    if directory:
        from refresh_recovery import write_json
        write_json(Path(directory) / "heartbeat.json", {"deadline": time.time() + limit, "phase": phase})


def recovery_marker(value):
    directory = os.environ.get("PERPKOL_SUPERVISOR_DIR")
    if directory:
        from refresh_recovery import write_json
        path = Path(directory) / "backup.json"
        if value is None:
            path.unlink(missing_ok=True)
        else:
            write_json(path, value)


_SCRATCH = None

def scratch():
    global _SCRATCH
    if _SCRATCH is None:
        _SCRATCH = tempfile.mkdtemp(prefix="perpkolscan-discarded-")
        atexit.register(shutil.rmtree, _SCRATCH, ignore_errors=True)
    return os.path.join(_SCRATCH, str(time.time_ns()))


def restore(files, move_to=None):
    """Restore only generated working-tree files after an unsuccessful cycle."""
    for p in published_paths():
        if p not in files and (ROOT / p).exists():
            target = ROOT / p
            if move_to is not None:
                dest = Path(move_to) / p
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(target), str(dest))
    for p, content in files.items():
        target = ROOT / p
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != content:
            target.write_bytes(content)


def tree_files(commit):
    names = git("ls-tree", "-r", "--name-only", "-z", commit, "--", "data", "README.md").stdout
    files = {}
    for raw in names.split(b"\0"):
        if raw:
            p = raw.decode()
            files[p] = git("show", f"{commit}:{p}").stdout
    return files


def checkout_remote(remote):
    """Move this dedicated Actions checkout to the remote commit."""
    if out("rev-parse", "HEAD") == remote:
        return
    current = snapshot()
    target = tree_files(remote)
    # Clean generated files first so checkout cannot encounter local changes.
    base = tree_files("HEAD")
    restore(base, move_to=scratch())
    try:
        git("checkout", "--quiet", "-B", "main", remote)
    except Exception:
        restore(current)
        raise
    restore(target, move_to=scratch())


def code_signature(commit="HEAD"):
    return git(
        "ls-tree", "-r", commit, "--", "pipeline",
        ".github/workflows/autonomous-refresh.yml",
    ).stdout


def merge_content(base, ours, theirs):
    if ours == base:
        return theirs
    if theirs == base or ours == theirs:
        return ours
    if base is None or ours is None or theirs is None:
        raise ConflictError("Conflicting data change on main")
    with tempfile.TemporaryDirectory(prefix="perpkolscan-merge-") as tmp:
        paths = []
        for i, content in enumerate((ours, base, theirs)):
            p = Path(tmp) / str(i)
            p.write_bytes(content)
            paths.append(str(p))
        p = subprocess.run(
            ["git", "merge-file", "-p", *paths],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
        )
        if p.returncode:
            raise ConflictError("Conflicting data or README change on main")
        return p.stdout


def merge_files(base, updated, remote):
    merged = {}
    for p in sorted(set(base) | set(updated) | set(remote)):
        value = merge_content(base.get(p), updated.get(p), remote.get(p))
        if value is not None:
            merged[p] = value
    return merged


def meaningful_change(before, after):
    """Ignore timestamps and timing-only changes when upstream data is identical."""
    ignored = {
        "updated_at", "scan_duration_sec", "last_run_at", "last_run_ist",
        "last_success_at", "last_success_ist", "next_refresh_at",
    }

    def strip(value):
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items() if k not in ignored}
        if isinstance(value, list):
            return [strip(v) for v in value]
        return value

    for p in set(before) | set(after):
        if p == "README.md":
            continue
        a, b = before.get(p), after.get(p)
        if a == b:
            continue
        if a is None or b is None:
            return True
        if p.endswith(".json"):
            if strip(json.loads(a)) != strip(json.loads(b)):
                return True
        else:
            return True
    return False


def validate(before):
    after = snapshot()
    required = [
        "data/health.json", "data/kol_snapshot.json", "data/meta.json",
        "data/meter.json", "data/roster_stats.json",
    ]
    missing = [p for p in set(before) | set(required) if p not in after]
    if missing:
        raise RuntimeError(f"Missing output files: {sorted(missing)}")
    parsed = {p: json.loads(v) for p, v in after.items() if p.startswith("data/") and p.endswith(".json")}
    health = parsed["data/health.json"]
    meta = parsed["data/meta.json"]
    if health.get("status") != "ok":
        raise RuntimeError(f"Refresh degraded: {health.get('last_error')}")
    if parsed["data/kol_snapshot.json"].get("meta", {}).get("updated_at") != meta.get("updated_at"):
        raise RuntimeError("Snapshot and metadata timestamps differ")
    if parsed["data/meter.json"].get("updated_at") != meta.get("updated_at"):
        raise RuntimeError("Meter and metadata timestamps differ")
    if health.get("last_success_at") != meta.get("updated_at"):
        raise RuntimeError("Health and metadata timestamps differ")
    old_health = json.loads(before.get("data/health.json", b"{}"))
    if old_health.get("last_success_at") and health["last_success_at"] < old_health["last_success_at"]:
        raise RuntimeError("Refresh produced an older snapshot")
    return after


def scan_content(before, after):
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    for p, content in after.items():
        if content == before.get(p):
            continue
        if len(content) >= 95 * 1024 * 1024:
            raise RuntimeError(f"Output file is too large: {p}")
        for pattern in SECRET_PATTERNS:
            if pattern.search(content):
                raise RuntimeError(f"Secret scan rejected {p}")
        if token and token.encode() in content:
            raise RuntimeError(f"Secret scan rejected {p}")


def run_pipeline():
    env = clean_env()
    env.update({
        "REFRESH_SOURCE": "github-actions",
        "SCAN_LIMIT": os.environ.get("SCAN_LIMIT") or "1600",
        "SCAN_WORKERS": "16",
        "WS_DURATION": "12",
        "WS_MAX_CHECK": "20",
        "CONN_BATCH": "25",
        "PROFILE_BATCH": "35",
        "PROFILE_WORKERS": "6",
        "BUILDER_DAYS": "4",
        "PYTHONUNBUFFERED": "1",
    })
    proc = subprocess.Popen(
        ["bash", "pipeline/run_actions_refresh.sh"],
        cwd=ROOT, env=env, start_new_session=True,
    )
    try:
        code = proc.wait(timeout=PIPELINE_TIMEOUT)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        raise
    # Stop any descendants left in the pipeline's process group.
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    if code:
        raise RuntimeError(f"Refresh pipeline exited with code {code}")


class ConflictError(RuntimeError):
    pass



class Publisher:
    def __init__(self):
        self.pending = None

    def publish(self):
        if self.pending is None:
            return True
        base, updated, message = self.pending
        for attempt in range(4):
            try:
                remote = fetch_remote()
                remote_files = tree_files(remote)
                merged = merge_files(base, updated, remote_files)
                scan_content(remote_files, merged)

                # Align the dedicated runner checkout with the remote branch.
                restore(tree_files("HEAD"), move_to=scratch())
                checkout_remote(remote)
                restore(merged, move_to=scratch())

                git("add", "--", "data", "README.md")
                if git("diff", "--cached", "--quiet", check=False).returncode == 0:
                    self.pending = None
                    log("Remote data is already current")
                    return True

                git("commit", "--quiet", "-m", message)
                commit = out("rev-parse", "HEAD")
                pushed = git("push", "origin", "HEAD:refs/heads/main", check=False)
                if pushed.returncode == 0:
                    self.pending = None
                    log(f"Committed and pushed {commit}")
                    return True
                log(f"Push failed: {pushed.stderr.decode(errors='replace').strip()}")

                # The push may have reached GitHub even if the connection failed.
                latest = fetch_remote()
                if latest == commit:
                    self.pending = None
                    log(f"Confirmed pushed commit {commit}")
                    return True
                # Keep the local data until the next attempt. The next attempt
                # restores this local commit to its own tree before syncing.
            except ConflictError as e:
                log(f"{e}; discarding unpublished cycle and keeping remote data")
                remote = fetch_remote()
                restore(tree_files("HEAD"), move_to=scratch())
                checkout_remote(remote)
                self.pending = None
                return False
            except Exception as e:
                log(f"Publish attempt {attempt + 1}/4 failed: {e}")
            if attempt < 3:
                time.sleep(5 * (attempt + 1))
        return False


def recorded_due(now):
    try:
        health = json.loads((ROOT / "data/health.json").read_text())
        value = health.get("next_refresh_at")
        if value:
            return min(float(value), now + INTERVAL)
        stamp = health.get("last_success_at")
        if stamp:
            dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            return min(dt.timestamp() + INTERVAL, now + INTERVAL)
    except (OSError, ValueError, TypeError):
        pass
    return now


def deploy_pages():
    try:
        retry(lambda: dispatch("pages.yml"), attempts=3, delay=10)
        return True
    except Exception as e:
        log(f"Pages dispatch failed; will retry next cycle: {e}")
        return False


def pages_needs_retry():
    try:
        runs = api("GET", "actions/workflows/pages.yml/runs?per_page=3").get("workflow_runs", [])
        if not runs:
            return True
        latest = runs[0]
        return latest.get("status") == "completed" and latest.get("conclusion") in (
            "failure", "cancelled", "timed_out", "startup_failure"
        )
    except Exception as e:
        log(f"Could not check Pages deployment: {e}")
        return False


def set_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def terminate(signum, frame):
    raise KeyboardInterrupt(f"Received signal {signum}")


def loop():
    started = time.time()
    job_started = float(os.environ.get("JOB_STARTED_AT") or started)
    deadline = job_started + LOOP_SECONDS
    initial_code = code_signature()
    publisher = Publisher()
    max_cycles = int(os.environ.get("MAX_CYCLES") or "0")
    progress(IDLE_SUPERVISION, "starting refresh loop")

    # A push commit can request a one-time handoff test in its message.
    # The successor always returns to the normal run duration.
    if os.environ.get("GITHUB_EVENT_NAME") == "push":
        message = out("log", "-1", "--format=%B", os.environ.get("GITHUB_SHA") or "HEAD", check=False)
        if "Test-Handoff: after-first-cycle" in message.splitlines():
            max_cycles = 1

    git("config", "user.name", NAME)
    git("config", "user.email", EMAIL)
    git("config", "core.compression", "9")

    remote = fetch_remote()
    checkout_remote(remote)
    now = time.time()
    supplied = os.environ.get("NEXT_DUE", "").strip()
    if supplied:
        try:
            due = min(float(supplied), now + INTERVAL)
        except ValueError:
            due = recorded_due(now)
    elif os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and os.environ.get("FORCE_REFRESH") == "true":
        due = now
    else:
        due = recorded_due(now)

    cycles = 0
    failures = 0
    deploy_pending = False
    signal.signal(signal.SIGTERM, terminate)

    def finish():
        set_output("next_due", int(due))
        set_output("cycles", cycles)

    finish()
    while True:
        progress(IDLE_SUPERVISION, "waiting for next refresh")
        finish()
        if due + CYCLE_ALLOWANCE > deadline:
            log("Run duration reached; handing over to the next workflow")
            break

        if due > time.time():
            when = datetime.fromtimestamp(due, timezone(timedelta(hours=5, minutes=30)))
            log(f"Next refresh at {when.strftime('%H:%M:%S IST')}")

        code_changed = False
        last_check = time.time()
        while True:
            progress(IDLE_SUPERVISION, "waiting for next refresh")
            try:
                if code_signature() != initial_code:
                    code_changed = True
                elif time.time() - last_check >= 120 and publisher.pending is None:
                    remote = fetch_remote()
                    last_check = time.time()
                    if code_signature(remote) != initial_code:
                        code_changed = True
            except Exception as e:
                log(f"Could not check for code updates: {e}")
                last_check = time.time()
            if code_changed:
                break
            remaining = due - time.time()
            if remaining <= 0:
                break
            time.sleep(min(30, remaining))

        if not code_changed and publisher.pending is None:
            try:
                remote = fetch_remote()
                if code_signature(remote) != initial_code:
                    code_changed = True
                elif remote != out("rev-parse", "HEAD"):
                    checkout_remote(remote)
            except Exception as e:
                log(f"Could not synchronize main: {e}")

        if code_changed:
            log("Pipeline code changed on main; handing over to a new run")
            break

        cycle_start = time.time()
        due = cycle_start + INTERVAL
        cycles += 1
        finish()
        progress(FULL_CYCLE_SUPERVISION, f"refresh cycle {cycles}")
        log(f"Starting refresh cycle {cycles}")

        if publisher.pending is not None:
            if publisher.publish():
                deploy_pending = True
            else:
                log("Previous commit is still unpublished; keeping it for the next cycle")
                failures += 1
                if failures >= MAX_CONSECUTIVE_FAILURES:
                    log("Repeated publishing failures; handing over to a fresh run")
                    break
                if max_cycles and cycles >= max_cycles:
                    break
                continue

        before = snapshot()
        work = Path(tempfile.mkdtemp(prefix="perpkolscan-cycle-"))
        state = ROOT / "pipeline" / "state"
        state_backup = work / "state"

        def rollback_state():
            if state_backup.exists():
                if state.exists():
                    shutil.rmtree(state)
                shutil.copytree(state_backup, state)

        interrupted = False
        published = False
        committed_locally = False
        cycle_ok = False
        try:
            state_missing = not state.exists()
            if state.exists():
                shutil.copytree(state, state_backup)
            saved_data = work / "data-backup"
            saved_data.mkdir()
            for name, content in before.items():
                dest = saved_data / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)
            recovery_marker({
                "backup": str(state_backup), "data": str(saved_data),
                "state_missing": state_missing,
            })
            run_pipeline()
            after = validate(before)

            # Commit every successful refresh so the site and repository show
            # a fresh timestamp every ten minutes.
            health_path = ROOT / "data" / "health.json"
            health = json.loads(health_path.read_text())
            health["next_refresh_at"] = int(due)
            health_path.write_text(json.dumps(health, indent=2) + "\n")
            # Keep larger data files already compact; compact the remaining
            # JSON outputs to reduce the size of each committed snapshot.
            for name in ("meta.json", "meter.json", "roster_stats.json"):
                p = ROOT / "data" / name
                p.write_text(json.dumps(json.loads(p.read_text()), separators=(",", ":")) + "\n")
            after = snapshot()
            scan_content(before, after)
            stamp = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M IST")
            publisher.pending = (before, after, f"data: refresh {stamp}")
            committed_locally = True
            recovery_marker(None)
            published = publisher.publish()
            cycle_ok = published
            if published:
                deploy_pending = True
            else:
                log("Data commit could not be pushed; retaining it for retry")
        except BaseException as e:
            log(f"Refresh cycle failed: {type(e).__name__}: {e}")
            if not committed_locally:
                restore(before, move_to=work / "discarded")
                rollback_state()
                log("Restored last-good data and pipeline state")
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                interrupted = True
                raise
        finally:
            recovery_marker(None)
            shutil.rmtree(work, ignore_errors=True)

        if interrupted:
            break

        failures = 0 if cycle_ok else failures + 1
        if failures >= MAX_CONSECUTIVE_FAILURES:
            log(f"{failures} consecutive refresh cycles failed; handing over to a fresh run")
            break

        if deploy_pending or pages_needs_retry():
            deploy_pending = not deploy_pages()

        if os.environ.get("GITHUB_ACTIONS") == "true":
            from refresh_recovery import ensure_monitor
            ensure_monitor()

        if due <= time.time():
            # Never pile up catch-up runs if a cycle overruns.
            due = time.time() + INTERVAL
        finish()

        if max_cycles and cycles >= max_cycles:
            log("Requested cycle limit reached; handing over to a normal successor")
            break

    progress(FULL_CYCLE_SUPERVISION, "finishing refresh run")
    if publisher.pending is not None:
        if publisher.publish():
            deploy_pages()
        else:
            log("Unpublished data remains; last remote data is unchanged")
    finish()


def handoff():
    info = retry(lambda: api("GET", f"actions/workflows/{WORKFLOW}"))
    if info.get("state") != "active":
        log("Refresh workflow is disabled; not starting a successor")
        return

    cycles = os.environ.get("CYCLES", "")
    if os.environ.get("REFRESH_RESULT") != "success":
        # Avoid a tight restart loop if runner setup itself is failing.
        log("Refresh job did not finish successfully; waiting before restarting")
        time.sleep(60)

    inputs = {"scan_limit": os.environ.get("SCAN_LIMIT") or "1600"}
    next_due = os.environ.get("NEXT_DUE", "").strip()
    if next_due:
        inputs["next_due"] = next_due
    elif cycles:
        inputs["next_due"] = str(int(recorded_due(time.time())))

    current = str(os.environ.get("GITHUB_RUN_ID", ""))
    for attempt in range(5):
        try:
            # Reuse a push-triggered or watchdog-triggered replacement.
            others = [r for r in active_runs() if str(r["id"]) != current]
            if others:
                log("A successor or queued run already exists: " + ", ".join(str(r["id"]) for r in others))
                return
            dispatch(WORKFLOW, inputs)
            return
        except Exception as e:
            log(f"Handoff attempt {attempt + 1}/5 failed: {e}")
            if attempt < 4:
                time.sleep(15 * (attempt + 1))
    raise RuntimeError("Could not start successor; watchdog will retry")


def watchdog():
    from refresh_recovery import watchdog as check
    check()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "loop"
    try:
        import faulthandler
        faulthandler.register(signal.SIGUSR1, all_threads=True)
        from refresh_recovery import supervise
        if mode == "loop":
            sys.exit(supervise())
        {"loop-child": loop, "handoff": handoff, "watchdog": watchdog}[mode]()
    except KeyboardInterrupt:
        log("Cancelled")
        sys.exit(130)
