"""Lead's memory guard, shared by steps 3 and 4.

Up to 3 containers. Each exit 137 / OOM kill / Docker daemon error drops one
level (3 -> 2 -> 1) and the run continues; the same on a run that started at 1
stops it. The level is saved, so a restart does not go back up, and the lead is
told of every change. Infra errors are never package results.
"""
import re
import subprocess
import threading
import time

from common import CACHE, Transient

START = 3
FLOOR = 1
LEAD = "t41"
STATE = CACHE / "concurrency.txt"
LOG = CACHE / "infra-events.log"

# Messages the docker CLI itself prints when the engine fails. A package's test
# output can contain similar text, so callers also require that the container
# script never reached its end.
DOCKER_RE = re.compile(
    r"dockerDesktopLinuxEngine|error waiting for container|"
    r"^docker: (Error|request returned)|^request returned 500 Internal Server Error for API route",
    re.I | re.M)


def tell_lead(message):
    try:
        subprocess.run(["hc", "send", LEAD, message], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        pass  # the lead may be gone; the infra log is the record


class Gate:
    def __init__(self, state=STATE, log=LOG, notify=tell_lead):
        self.state, self.log, self.notify = state, log, notify
        self.level = int(state.read_text(encoding="utf-8")) if state.exists() else START
        self.active = 0
        self.stopped = threading.Event()
        self.cv = threading.Condition()

    def acquire(self):
        """Wait for a slot; returns the level this run starts at, None if stopped."""
        with self.cv:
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
                self.level = max(FLOOR, min(self.level, started_at - 1))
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
