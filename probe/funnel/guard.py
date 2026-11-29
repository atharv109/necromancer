"""Lead's memory guard, shared by steps 3 and 4.

Up to 8 containers. Each exit 137 / OOM kill / Docker daemon error drops one
rung (8 -> 4 -> 2 -> 1) and the run continues; the same on a run that started
at 1 stops it. Low free host memory (< 1 GB) drops 8 to 4 before the next
container starts. The level is saved, so a restart does not go back up, and the
lead is told of every change. Infra errors are never package results.
"""
import ctypes
import datetime
import os
import re
import shutil
import subprocess
import threading
import time

from common import CACHE, HERE, Transient, append_jsonl, read_jsonl

LEVELS = tuple(int(value.strip()) for value in os.environ.get(
    "NECRO_LEVELS", "8,4,2,1").split(",") if value.strip())
if not LEVELS:
    raise ValueError("NECRO_LEVELS must contain at least one integer")
START = LEVELS[0]
FLOOR = LEVELS[-1]
TIGHT_LEVEL = int(os.environ.get("NECRO_TIGHT_LEVEL", "4"))
MIN_HOST_FREE = float(os.environ.get("NECRO_MIN_HOST_FREE_GB", "1")) * 1024 ** 3
LEAD = "t41"
STATE = CACHE / "concurrency.txt"
LOG = CACHE / "infra-events.log"
STRIKES = HERE / "oom-strikes.jsonl"
QUARANTINE = HERE / "quarantine.md"

# Messages the docker CLI itself prints when the engine fails. A package's test
# output can contain similar text, so callers also require that the container
# script never reached its end.
DOCKER_RE = re.compile(
    r"dockerDesktopLinuxEngine|error waiting for container|"
    r"^docker: (Error|request returned)|^request returned 500 Internal Server Error for API route",
    re.I | re.M)


def tell_lead(message):
    if shutil.which("hc") is None:
        print("INFRA hc unavailable; lead notification logged only: " + message, flush=True)
        return
    try:
        subprocess.run(["hc", "send", LEAD, message], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        pass  # the lead may be gone; the infra log is the record


def below(level):
    """The next rung down from `level`."""
    return next((rung for rung in LEVELS if rung < level), FLOOR)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
        (n, ctypes.c_ulonglong) for n in (
            "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
            "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]


def _linux_mem_available(path="/proc/meminfo"):
    try:
        for line in open(path, encoding="ascii"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


def host_free_bytes():
    """Available physical memory on this host, or None if unknown."""
    if os.name != "nt":
        return _linux_mem_available()
    try:
        status = _MemoryStatus(dwLength=ctypes.sizeof(_MemoryStatus))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.ullAvailPhys
    except (AttributeError, OSError):
        pass
    return None


class Gate:
    def __init__(self, state=STATE, log=LOG, notify=tell_lead):
        self.state, self.log, self.notify = state, log, notify
        self.level = int(state.read_text(encoding="utf-8")) if state.exists() else START
        self.active = 0
        self.stopped = threading.Event()
        self.cv = threading.Condition()

    def acquire(self):
        """Wait for a slot; returns the level this run starts at, None if stopped."""
        free = host_free_bytes()
        with self.cv:
            if self.level > TIGHT_LEVEL and free is not None and free < MIN_HOST_FREE:
                self.level = TIGHT_LEVEL
                self.state.write_text(str(self.level), encoding="utf-8")
                line = "%s: host free memory %.1f GB -> level %d" % (
                    time.strftime("%H:%M:%S"), free / 1024 ** 3, self.level)
                with self.log.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
                print("INFRA " + line, flush=True)
            while self.active >= self.level and not self.stopped.is_set():
                self.cv.wait(1)
            if self.stopped.is_set():
                return None
            self.active += 1
            return self.level

    def release(self):
        with self.cv:
            self.active -= 1
            self.cv.notify_all()

    def infra(self, started_at, why):
        """Report an infra failure seen by a run that started at `started_at`.
        One engine crash hits every running container; those all started at the
        same level, so it lowers the level once."""
        with self.cv:
            stop = started_at <= FLOOR
            before = self.level
            if stop:
                self.stopped.set()
            else:
                self.level = max(FLOOR, min(self.level, below(started_at)))
                self.state.write_text(str(self.level), encoding="utf-8")
            changed = stop or self.level != before
            summary = "%s started_at=%d -> %s" % (
                time.strftime("%H:%M:%S"), started_at,
                "STOP" if stop else "level %d" % self.level)
            # `why` can quote container output, which package code controls: it
            # goes to the local log only, never into a message to an agent.
            line = "%s: %s" % (summary, " ".join(why.split())[:300])
            with self.log.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
            print("INFRA " + line, flush=True)
            self.cv.notify_all()
        if changed:
            self.notify("funnel guard %s (details: %s)" % (summary, self.log))


class OomStrikes:
    """Persistent per-package container-memory strikes shared by funnel steps."""

    def __init__(self, path=STRIKES, quarantine=QUARANTINE):
        self.path, self.quarantine = path, quarantine
        self.lock = threading.Lock()

    def hit(self, name, step, reason):
        """Record a strike and return the quarantine reason on strike two+.

        The caller still treats strike one as infra.  A package already at two
        strikes remains quarantined and is never allowed to lower the gate.
        """
        with self.lock:
            previous = [r for r in read_jsonl(self.path) if r.get("name") == name]
            ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
            strike = {"name": name, "step": step, "ts": ts, "reason": reason}
            append_jsonl(self.path, strike)
            strikes = previous + [strike]
            if len(strikes) < 2:
                return None
            first_two = strikes[:2]
            steps = ", ".join(r["step"] for r in first_two)
            why = "quarantined: container memory cap hit twice (%s)" % steps
            if len(previous) == 1:
                if not self.quarantine.exists():
                    self.quarantine.write_text("# Quarantined packages\n\n", encoding="utf-8")
                with self.quarantine.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write("- **%s** — %s; %s; %s\n" % (
                        name,
                        ", ".join("%s at %s" % (r["step"], r["ts"]) for r in first_two),
                        why,
                        "; ".join(r["reason"] for r in first_two)))
            return why


class OomWatcher:
    """Live `docker events` stream. Records containers that were OOM killed (which
    can leave the container's exit code at 0) or that died with exit 137 without
    anyone asking docker to kill them (our own timeouts emit `kill` first)."""

    def __init__(self):
        self.names = []
        self.killed = set()
        self.proc = None
        self.closed = False
        threading.Thread(target=self._run, daemon=True).start()

    def feed(self, line):
        action, name, code = (line.strip().split("|") + ["", ""])[:3]
        if action == "kill":
            self.killed.add(name)
        elif action == "oom" or (action == "die" and code == "137" and name not in self.killed):
            self.names.append(name)

    def _run(self):
        while not self.closed:
            self.proc = subprocess.Popen(
                ["docker", "events", "--filter", "event=oom", "--filter", "event=die",
                 "--filter", "event=kill", "--format",
                 "{{.Action}}|{{.Actor.Attributes.name}}|{{.Actor.Attributes.exitCode}}"],
                stdout=subprocess.PIPE, text=True)
            for line in self.proc.stdout:
                self.feed(line)
            if not self.closed:
                time.sleep(10)  # engine went away: reconnect

    def hit(self, start_index, match):
        """True if a container selected by `match` was memory-killed since start_index."""
        time.sleep(1)  # the event can trail the container's exit
        return any(match(n) for n in self.names[start_index:])

    def close(self):
        self.closed = True
        if self.proc:
            self.proc.kill()


def wait_for_docker(limit_s=900):
    t0 = time.monotonic()
    while subprocess.run(["docker", "info"], capture_output=True).returncode:
        if time.monotonic() - t0 > limit_s:
            raise Transient("docker engine unavailable for %d s" % limit_s)
        time.sleep(15)
