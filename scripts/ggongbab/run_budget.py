"""Per-process limits for the scheduled refresh and projection. No payload logging."""
import atexit
import os
from dataclasses import dataclass


@dataclass
class Budget:
    stage: str
    requests: int = 0
    wire: int = 0
    ai: int = 0
    stopped: int = 0

    def check(self, exceeded):
        if exceeded:
            # Do not let optional reads or the parser catch this and publish partial data.
            self.stopped = 1
            raise SystemExit("Refresh safety limit reached. Check the aggregate counters.")

    def before_db(self):
        self.check(self.requests >= 500)
        self.requests += 1

    def received(self, size):
        self.wire += size
        self.check(self.wire > 1_500_000)

    def before_ai(self):
        self.check(self.ai >= 10)
        self.ai += 1

    def report(self):
        print(f"::notice title=Refresh totals::BBOPS1 {self.stage} {self.requests} "
              f"{self.wire} {self.ai} {self.stopped}", flush=True)


stage = os.getenv("BABDODUK_BUDGET_STAGE")
budget = Budget(stage) if stage in ("refresh", "sync") else None
if budget:
    atexit.register(budget.report)
