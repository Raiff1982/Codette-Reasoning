"""Is it worth verifying this before using it? Jonathan Harrison's rule, 2026-12-26:

    verification_value = (risk_before - expected_risk_after) * error_cost - verification_cost
    if safety requires verification: verify.  Else verify if the value is above zero, and otherwise defer.

It keeps four things apart: how uncertain a conclusion is, how much an error would matter, how much checking would help, and what checking costs. The idea is known
in decision theory as the value of information. Costs share one unit. error_cost is set by people, never learned. expected_risk_after is the
risk once what the check finds has been put right; a check that nobody acts on changes nothing.

`remember=True` is the assistant's addition: a deferred risk is carried to the next decision about the same conclusion, so many small ones add up. (This is the stock
"rent until you have paid the price of buying" rule.) Deferred is never the same as verified: `unverified()` lists what is waiting.
"""
import math
import threading


def verification_value(risk_before: float, expected_risk_after: float, error_cost: float, verification_cost: float) -> float:
    for r in (risk_before, expected_risk_after):
        if not 0 <= r <= 1:                      # also refuses nan
            raise ValueError("a risk is a share from 0 to 1")
    if not all(math.isfinite(c) and c >= 0 for c in (error_cost, verification_cost)):
        raise ValueError("a cost is a finite number, 0 or more")
    return (risk_before - expected_risk_after) * error_cost - verification_cost


class Verifier:
    def __init__(self, remember: bool = False):
        self.remember, self._waiting, self._lock = remember, {}, threading.Lock()

    def should_verify(self, name: str, risk: float, error_cost: float, verification_cost: float, catches: float = 1.0, safety: bool = False) -> bool:
        """catches: the share of errors this check finds. Safety comes first and is never weighed; anything unreadable about the numbers raises, so a
        caller cannot mistake it for "no need". When it says yes, call verified() once it has been done."""
        if safety:
            return True
        if not 0 <= catches <= 1:
            raise ValueError("catches is a share from 0 to 1")
        value = verification_value(risk, risk * (1 - catches), error_cost, verification_cost)
        with self._lock:
            carried = self._waiting.get(name, 0.0)
            if value + (carried if self.remember else 0.0) > 0:
                return True
            self._waiting[name] = carried + risk * catches * error_cost
            return False

    def verified(self, name: str):
        with self._lock:
            self._waiting.pop(name, None)

    def unverified(self) -> dict:
        """Conclusions used without a check since the last one, and the expected cost that has built up."""
        with self._lock:
            return dict(self._waiting)
