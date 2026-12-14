"""Running one solver job so that a timeout ends that job's own processes and nothing else (PE-1.4 closure, docs/38 section 10).

Before: on a timeout the drivers ran `pkill z3`, which also ended the solvers of every other formal job on the machine; those jobs then
finished without a verdict and were reported UNKNOWN (it happened in PE-1.4: docs/37, M4). Now a job runs in a process group of its own and
only that group is ended.
"""
import os, signal, subprocess


class Result:
    def __init__(self, stdout, stderr, returncode):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


def run(cmd, timeout, cwd=None):
    """-> Result; raises subprocess.TimeoutExpired after having ended the job's own process group."""
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)      # the session leader's id is the group's id: yosys-smtbmc and the z3 it started
        except ProcessLookupError:
            pass
        p.communicate()
        raise
    return Result(out, err, p.returncode)
