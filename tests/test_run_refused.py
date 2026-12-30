"""Epic 9's one test: a run that no model answered costs nothing, and a sign of life comes right after a nap. The spec
is specs/epic-9/tasks.md. It takes about 15 seconds. WARPURSE_UNDER_TEST and WARPURSE_CASES work as in test_run.py."""

import json
import os
import subprocess
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests.test_money import Budgets, cents
from tests.test_run import RUN, until
from tests.test_run_money import EVERY, NO_COST, desk, said

CASES = os.environ.get("WARPURSE_CASES") or "ABCDE"
KINDS = "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"
UNUSED = dict.fromkeys(KINDS, 0)
# What Claude Code 2.1.358 prints when it's turned away before the first answer, without the parts that don't matter.
REFUSED = {"type": "result", "subtype": "success", "is_error": True, "num_turns": 1, "duration_api_ms": 0,
           "result": "Not logged in \u00b7 Please run /login", "total_cost_usd": 0, "usage": UNUSED, "modelUsage": {}}
MODEL = {"claude": {"inputTokens": 5, "outputTokens": 5, "costUSD": 0}}
GONE = object()  # stands for a field that isn't there
# Starts the launcher with an ordinary clock that jumps once a file is there.
JUMP = """import importlib.util, pathlib, sys, time
real, jumped = time.time, pathlib.Path(__file__).with_name("jump")
time.time = lambda: real() + (%d if jumped.exists() else 0)
spec = importlib.util.spec_from_file_location("run", %r)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
run.EVERY, run.GRACE = %s, 2
sys.exit(run.main())
"""


def changed(**fields):
    """Return the refused run's output with some fields changed or left out."""
    return json.dumps({name: value for name, value in (REFUSED | fields).items() if value is not GONE}) + "\n"


class RunRefused(unittest.TestCase):
    def case_a(self):
        """A run is refused before any answer, and its money is free for another task."""
        messages = json.dumps([{"type": "system", "subtype": "init"}, REFUSED, {"type": "system"}]) + "\n"
        for says in changed(), messages, changed(total_cost_usd=0.0):
            with desk(250, says) as it:
                Budgets.plant(it.records, cents("toy/e1/epic", 250) | cents("toy/e1/t2/task", 250))
                claim = "claim", "--agent=new", "--task=t2"
                self.assertEqual(it.records.run(*claim)[:2], (3, '{"refused": "budget"}'))
                self.assertEqual(said(it.launch("claude", "-p", "say(); sys.exit(1)")), (1, says, ""))
                self.assertEqual(it.facts(), (1, 1, 0))
                self.assertEqual(it.records.run(*claim)[0], 0, "the money of the refused run should be free")

    def case_b(self):
        """A cost of zero that doesn't prove that no model answered, so the whole amount stays charged."""
        crash = "error_during_execution"
        rows = [changed(subtype=crash), changed(subtype=crash, modelUsage=MODEL), changed(subtype=GONE)]
        rows += [changed(modelUsage=used) for used in (MODEL, GONE, None, [])]
        rows += [changed(usage=used) for used in (GONE, None, {}, [])]
        for kind in KINDS:
            rows += [changed(usage=UNUSED | {kind: 50000}), changed(usage={k: 0 for k in KINDS if k != kind})]
        rows += [changed(total_cost_usd=cost) for cost in ("0", False, None, GONE)]
        paid = REFUSED | {"total_cost_usd": 2.2, "modelUsage": MODEL}
        rows += [json.dumps([paid, REFUSED]) + "\n", json.dumps([REFUSED, REFUSED | {"subtype": crash}]) + "\n"]
        with ThreadPoolExecutor(4) as pool:
            for says, (ended, facts) in zip(rows, pool.map(self.run_one, rows)):
                self.assertEqual(ended, (1, says, NO_COST))
                self.assertEqual(facts, (1, 1, None), says)

    def run_one(self, says):
        with desk(250, says) as it:
            return said(it.launch("claude", "-p", "say(); sys.exit(1)")), it.facts()

    def case_c(self):
        """The same refused run for a claim without an amount."""
        with desk(says=changed()) as it:
            self.assertEqual(said(it.launch("claude", "-p", "say(); sys.exit(1)")), (1, changed(), ""))
            self.assertEqual(it.facts(), (1, 0, None))

    def jump(self, it, seconds, every):
        """Start an agent, and then let the ordinary clock jump. Return the number of signs before that."""
        (it.top / "quick.py").write_text(JUMP % (seconds, RUN, every))
        it.launch_agent("child")
        before = it.signs()
        (it.top / "jump").touch()
        return before

    def case_d(self):
        """The machine naps for 20 minutes, with the real interval."""
        with desk() as it:
            self.assertEqual(self.jump(it, 20 * 60, "run.EVERY"), 1)
            until(lambda: it.signs() > 1, "no sign of life after the nap", 10)
            time.sleep(10)
            self.assertEqual(it.signs(), 2, "signs with one nap, and the first")

    def case_e(self):
        """The ordinary clock is set back by an hour."""
        with desk() as it:
            before, began = self.jump(it, -3600, EVERY), time.monotonic()
            time.sleep(4.3 * EVERY)
            most = max(5, int((time.monotonic() - began) / EVERY) + 1)  # a busy machine makes this longer
            self.assertIn(it.signs() - before, range(3, most + 1), "signs in about four intervals")

    def one(self, case):
        """Return what went wrong in a case, or nothing."""
        try:
            getattr(self, "case_" + case.lower())()
        except (AssertionError, subprocess.TimeoutExpired) as error:
            return str(error)[-1500:] or repr(error)

    def test_a_refused_run_is_free_and_a_nap_is_noticed(self):
        with ThreadPoolExecutor(len(CASES)) as pool:
            for case, problem in zip(CASES, pool.map(self.one, CASES)):
                with self.subTest(case=case, what=getattr(self, "case_" + case.lower()).__doc__):
                    if problem:
                        self.fail(problem)


if __name__ == "__main__":
    unittest.main()
