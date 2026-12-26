"""Pure deterministic temporal controller; frequencies are scheduler Hz, not EEG."""
from dataclasses import dataclass
from enum import Enum
import math

TAU = math.tau
DOMAINS = ("delta", "theta", "alpha", "beta", "gamma")

class Mode(str, Enum):
    FIXED = "fixed"
    ADAPTIVE = "adaptive"
    PHASE = "phase"
    PAC = "pac"
    COUPLED = "coupled"

@dataclass(frozen=True)
class State:
    uncertainty: float = 0.0
    complexity: float = 0.0
    novelty: float = 0.0
    load: float = 0.0

    def __post_init__(self):
        for v in (self.uncertainty, self.complexity, self.novelty, self.load):
            if not math.isfinite(v) or not 0 <= v <= 1:
                raise ValueError("state values must be finite and in [0,1]")

@dataclass(frozen=True)
class Band:
    name: str
    base: float
    low: float
    high: float
    sensitivity: tuple[float, float, float, float]

BANDS = (
    Band("delta", .5, .125, 1.5, (.1,.3,.6,.4)),
    Band("theta", 1, .25, 3, (.6,.5,.7,.5)),
    Band("alpha", 2, .5, 6, (.7,.3,.4,.5)),
    Band("beta", 4, 1, 12, (.5,.9,.5,.7)),
    Band("gamma", 8, 2, 24, (.8,.8,.8,.9)),
)

def clip(x, lo, hi):
    return min(hi, max(lo, x))

@dataclass(frozen=True)
class Tick:
    due: tuple[str, ...]
    phases: tuple[float, ...]
    frequencies: tuple[float, ...]
    gamma_gate: float

class Controller:
    """One-way harmonic phase pull and theta-phase gamma duty modulation.
    Euler stepping with bounded dt. Missed cycles coalesce (not replayed).
    """
    def __init__(self, mode=Mode.COUPLED, strength=2.0, pac_depth=.8):
        self.mode = Mode(mode)
        if not math.isfinite(strength) or not 0 <= strength <= 10:
            raise ValueError("strength must be in [0,10] rad/s")
        if not math.isfinite(pac_depth) or not 0 <= pac_depth <= 1:
            raise ValueError("pac_depth must be in [0,1]")
        self.strength = strength
        self.depth = pac_depth
        self.phases = [0.] * len(BANDS)
        self.credit = 0.

    def step(self, state: State, dt: float) -> Tick:
        if not math.isfinite(dt) or not 0 < dt <= .01:
            raise ValueError("dt must be in (0, .01] seconds")
        old = self.phases[:]
        rates, due = [], []
        phase_enabled = self.mode in (Mode.PHASE, Mode.COUPLED)
        pac_enabled = self.mode in (Mode.PAC, Mode.COUPLED)
        gate = 1 - self.depth * (1 - math.cos(old[1])) / 2 if pac_enabled else 1.
        for i, band in enumerate(BANDS):
            a,b,c,d = band.sensitivity
            drive = a*state.uncertainty+b*state.complexity+c*state.novelty-d*state.load
            f = band.base if self.mode == Mode.FIXED else band.base * math.exp(drive)
            pull = self.strength * math.sin(2*old[i-1]-old[i]) / TAU if phase_enabled and i else 0.
            f = clip(f + pull, band.low, band.high)
            rates.append(f)
            raw = old[i] + TAU*f*dt
            self.phases[i] = raw % TAU
            if raw >= TAU:
                if i == 4:
                    self.credit += gate
                    if self.credit + 1e-12 >= 1:
                        self.credit = max(0., self.credit - 1)
                        due.append(band.name)
                else:
                    due.append(band.name)
        return Tick(tuple(due), tuple(self.phases), tuple(rates), gate)
