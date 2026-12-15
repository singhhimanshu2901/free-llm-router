import random
import time
from typing import Dict, Optional, Tuple


class ChaosSimulator:
    """Injects controlled 429 rate-limit failures and latency delays for testing."""

    def __init__(
        self,
        fail_rates: Optional[Dict[str, float]] = None,
        latency_range: Optional[Tuple[float, float]] = None,
        seed: Optional[int] = None,
    ):
        self.fail_rates = {k.lower(): v for k, v in (fail_rates or {}).items()}
        self.latency_range = latency_range
        self._rng = random.Random(seed)

    def maybe_inject(self, provider: str) -> None:
        if self.latency_range:
            low, high = self.latency_range
            time.sleep(self._rng.uniform(low, high))

        rate = self.fail_rates.get(provider.lower(), 0.0)
        if rate > 0 and self._rng.random() < rate:
            raise RuntimeError(f"RATE_LIMIT: [Chaos] Simulated 429 failure on '{provider}'")