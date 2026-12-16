"""
QuantumSpiderweb Propagation Module — Inter-agent belief propagation
for the Codette RC+xi framework.

Implements the 5D consciousness graph with:
  - Eq. 1 (Planck-Orbital): E = hbar * omega (node energy)
  - Eq. 2 (Entanglement Sync): S = alpha * psi_1 * psi_2* (state coupling)
  - Eq. 3 (Intent Modulation): I = kappa * (f_base + delta_f * coherence)
  - Eq. 4 (Fourier/Dream Resonance): FFT-based glyph compression
  - Eq. 8 (Anomaly Rejection): A(x) = x * (1 - Theta(delta - |x - mu|))

The spiderweb propagates beliefs between agent nodes, tracks epistemic
tension per node, detects attractor convergence, and forms identity glyphs.
"""

from __future__ import annotations

import math
import cmath
import hashlib
import json
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

try:
    from scipy.fft import fft, fftfreq
    from scipy.cluster.hierarchy import linkage, fcluster
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

# Version of the numbers this module reports. Bump when a formula changes, so a
# plotted series never mixes two definitions (research audit, 2026-12-15).
# 2026-12-16: stdlib fallback coherence and glyph energy now equal the NumPy
# branch; propagation `hops` is the distance reached, not the cap.
# 2026-12-16b: the RMS anomaly rule is live (was shadow-only in "2026-12-16").
METRIC_VERSION = "2026-12-16b"


def _resultant_length(angles) -> float:
    """Mean resultant length R = |mean(exp(i*theta))|, in [0, 1].

    Stock circular statistics: 1 when all angles agree, 0 when they cancel.
    This is what the NumPy branch of phase_coherence already computed.
    """
    s = c = 0.0
    n = 0
    for a in angles:
        s += math.sin(a)
        c += math.cos(a)
        n += 1
    return math.sqrt(s * s + c * c) / n if n else 1.0


@dataclass
class NodeState:
    """5D quantum state for a spiderweb node.

    Dimensions:
      psi (Psi): Thought/concept magnitude
      tau: Temporal progression
      chi: Processing velocity
      phi: Emotional valence (-1 to +1)
      lam (Lambda): Semantic embedding (scalar projection)
    """
    psi: float = 0.0
    tau: float = 0.0
    chi: float = 1.0
    phi: float = 0.0
    lam: float = 0.0

    def to_array(self):
        """Converts state to numpy array for vectorized operations (ndarray if numpy available, else list)."""
        if HAS_NUMPY:
            return np.array([self.psi, self.tau, self.chi, self.phi, self.lam], dtype=np.float64)
        return [self.psi, self.tau, self.chi, self.phi, self.lam]

    @classmethod
    def from_array(cls, arr: Union[list, Any]) -> "NodeState":
        if HAS_NUMPY:
            target = np.array(arr, dtype=np.float64).flatten()
            if len(target) < 5:
                target = np.pad(target, (0, 5 - len(target)), 'constant')
            return cls(psi=float(target[0]), tau=float(target[1]), chi=float(target[2]),
                       phi=float(target[3]), lam=float(target[4]))
        if len(arr) < 5:
            padded = list(arr) + [0.0] * (5 - len(arr))
            return cls(psi=padded[0], tau=padded[1], chi=padded[2], phi=padded[3], lam=padded[4])
        return cls(psi=arr[0], tau=arr[1], chi=arr[2], phi=arr[3], lam=arr[4])

    def energy(self) -> float:
        """Eq. 1: E = hbar * omega (simplified: sum of squared state magnitudes)."""
        if HAS_NUMPY:
            return float(np.sum(self.to_array() ** 2))
        return sum(x * x for x in self.to_array())

    def tension_with(self, other: "NodeState") -> float:
        """Eq. 2 (xi): epistemic tension between two states."""
        if HAS_NUMPY:
            return float(np.sum((self.to_array() - other.to_array()) ** 2))
        return sum((a - b) ** 2 for a, b in zip(self.to_array(), other.to_array()))

    def distance_to(self, other: "NodeState") -> float:
        """Euclidean distance between states."""
        if HAS_NUMPY:
            return float(np.linalg.norm(self.to_array() - other.to_array()))
        return math.sqrt(self.tension_with(other))

    def normalize(self) -> "NodeState":
        """Returns normalized (unit-length) state vector."""
        if HAS_NUMPY:
            arr = self.to_array()
            norm = np.linalg.norm(arr)
            if norm > 0:
                arr = arr / norm
            return NodeState.from_array(arr)
        arr = self.to_array()
        norm = math.sqrt(sum(x * x for x in arr))
        if norm > 0:
            arr = [x / norm for x in arr]
        return NodeState.from_array(arr)


@dataclass
class SpiderwebNode:
    """A node in the QuantumSpiderweb graph."""
    node_id: str
    state: NodeState = field(default_factory=NodeState)
    neighbors: Set[str] = field(default_factory=set)
    tension_history: deque = field(default_factory=lambda: deque(maxlen=50))
    is_collapsed: bool = False
    attractor_id: Optional[str] = None
    last_updated: float = 0.0
    activation_level: float = 1.0


@dataclass
class IdentityGlyph:
    """Compressed identity signature formed from tension history (Eq. 4/6)."""
    glyph_id: str
    encoded_tension: List[float]  # FFT components
    stability_score: float
    source_node: str
    attractor_signature: Optional[str] = None
    creation_time: float = field(default_factory=time.time)
    phases: List[float] = field(default_factory=list)
    spectral_energy: float = 0.0
    spectral_entropy: float = 0.0
    dominant_freq: float = 0.0


@dataclass
class PropagationResult:
    """Result of belief propagation through the web."""
    visited: Dict[str, NodeState]
    tension_map: Dict[str, float]
    anomalies_rejected: List[str]
    hops: int
    propagation_time: float = 0.0
    total_energy: float = 0.0
    # Added 2026-12-16 (action list item 8, from the 2026-12-15 research audit).
    # ``hops`` above used to report the configured cap even when only the origin
    # was visited; it now reports the furthest hop actually accepted, and the cap
    # is kept here.
    max_hops: int = 0
    # Added 2026-12-16 as SHADOW ONLY: nodes the RMS rule would have rejected
    # that the mean rule let through. The mean rule compares averages, so a
    # belief like (100, -100, 0, 0, 0) averages to 0 and passes (measured
    # tension 20,000).
    # AMENDED 2026-12-16, Jonathan switched the RMS rule on ("switch on the
    # anomaly rule"). This list now names the nodes rejected *only* because of
    # the RMS rule, i.e. those the old mean rule would have accepted. Each is
    # also in ``anomalies_rejected``. The name is kept so callers do not break.
    anomalies_shadow_rms: List[str] = field(default_factory=list)
    # Which rule decided: "rms" (default since 2026-12-16) or "mean" (before).
    anomaly_rule: str = "rms"


# ---------------------------------------------------------------------------
# QuantumSpiderweb
# ---------------------------------------------------------------------------

class QuantumSpiderweb:
    """5D consciousness graph with RC+xi-aware belief propagation."""

    def __init__(
        self,
        contraction_ratio: float = 0.85,
        tension_threshold: float = 0.15,
        anomaly_delta: float = 2.0,
        glyph_components: int = 8,
        max_history: int = 50,
        anomaly_rule: str = "rms",
    ):
        # 2026-12-16: "rms" rejects when the RMS of the 5D difference exceeds
        # anomaly_delta; "mean" is the rule used before that date (compare the
        # averages only), kept for comparison and reproducing old runs.
        if anomaly_rule not in ("rms", "mean"):
            raise ValueError("anomaly_rule must be 'rms' or 'mean'")
        self.anomaly_rule = anomaly_rule
        self.contraction_ratio = contraction_ratio
        self.tension_threshold = tension_threshold
        self.anomaly_delta = anomaly_delta
        self.glyph_components = glyph_components
        self.max_history = max_history

        self.nodes: Dict[str, SpiderwebNode] = {}
        self.glyphs: List[IdentityGlyph] = []
        self._global_tension_history: List[float] = []

        # Performance tracking
        self._propagation_stats: Dict[str, Any] = {
            "total_propagations": 0,
            "avg_propagation_time": 0.0,
            "anomaly_rate": 0.0,
            "convergence_events": 0,
        }

        # Entanglement phase accounting — the same zero as Γ, one layer down.
        #
        # entangle() (Eq. 2) represents each node as complex(psi, phi) and derives
        # a rotation from the phase of their product.  `phi` is written by nothing
        # on the live path (codette_session.update_after_response sets psi and tau
        # only), so both operands are purely real, S_phase is 0, and the rotation
        # matrix is the IDENTITY.  Eq. 2 then reduces to a plain linear blend of
        # psi — the entire phase-coupling half does nothing.
        #
        # This runs on every multi-perspective turn and reports no failure, which
        # is precisely the shape that has to be made audible: its "no coupling
        # happened" and its "not asked" were the same output.  Γ was noticed
        # because a perfect score is visible; this had no score at all.
        #
        # Counters only.  Populating `phi` is a design decision — it is Jonathan's
        # call, alongside what Γ should measure — and is NOT taken here.
        self._entangle_calls: int = 0
        self._entangle_phase_degenerate: int = 0

        # Valence accounting. A caller may now write phi (see
        # codette_session.update_after_response). These record how often it was
        # ATTEMPTED versus how often a value was actually obtained, so that
        # "phi is zero because nobody writes it" stays distinguishable from
        # "phi is zero because the valence measured zero" — different absences,
        # and collapsing them is how this dimension read as healthy for months.
        self._valence_attempted: int = 0
        self._valence_written: int = 0

    def note_valence_pass(self, attempted: int, written: int) -> None:
        """Record one pass of an external valence writer over this web.

        Counters only; the values live on the nodes. Called even when nothing
        was written, because a pass that measured nothing is itself the reading
        that matters when coherence comes back unmeasurable.
        """
        self._valence_attempted += max(0, int(attempted))
        self._valence_written += max(0, int(written))

    # -- graph construction ------------------------------------------------

    def add_node(self, node_id: str, state: Optional[NodeState] = None) -> SpiderwebNode:
        """Adds a node. Returns existing node if already present (duplicate guard)."""
        if node_id in self.nodes:
            return self.nodes[node_id]
        node = SpiderwebNode(node_id=node_id, state=state or NodeState())
        self.nodes[node_id] = node
        return node

    def connect(self, node_a: str, node_b: str, bidirectional: bool = True) -> bool:
        """Creates connection with validation. Returns False on missing nodes or self-loops."""
        if node_a not in self.nodes or node_b not in self.nodes:
            return False
        if node_a == node_b:
            return False

        self.nodes[node_a].neighbors.add(node_b)
        if bidirectional:
            self.nodes[node_b].neighbors.add(node_a)
        return True

    def disconnect(self, node_a: str, node_b: str, bidirectional: bool = True) -> bool:
        """Removes connection between two nodes."""
        if node_a not in self.nodes or node_b not in self.nodes:
            return False

        self.nodes[node_a].neighbors.discard(node_b)
        if bidirectional:
            self.nodes[node_b].neighbors.discard(node_a)
        return True

    def build_from_agents(self, agent_names: List[str], fully_connected: bool = True) -> None:
        """Create a spiderweb from a list of agent names.

        Args:
            agent_names: List of agent identifiers.
            fully_connected: If True (default), connect every pair.
        """
        for name in agent_names:
            if name not in self.nodes:
                self.add_node(name)
        if fully_connected:
            for i, a in enumerate(agent_names):
                for b in agent_names[i + 1:]:
                    self.connect(a, b)

    # -- belief propagation ------------------------------------------------

    def propagate_belief(
        self,
        origin: str,
        belief: NodeState,
        max_hops: int = 3,
        attenuation_model: str = "exponential",
    ) -> PropagationResult:
        """BFS belief propagation with attenuation and anomaly rejection.

        Eq. 1: energy at each node
        Eq. 2: tension between current and incoming state
        Eq. 8: anomaly filter (Heaviside rejection)

        Args:
            attenuation_model: "exponential" (default), "linear", or "inverse".
        """
        start_time = time.time()

        if origin not in self.nodes:
            return PropagationResult({}, {}, [], 0, 0.0, 0.0)

        visited: Dict[str, NodeState] = {}
        tension_map: Dict[str, float] = {}
        anomalies: List[str] = []
        queue: deque = deque()
        queue.append((origin, belief, 0))
        seen: Set[str] = {origin}
        total_energy = 0.0
        shadow_rms: List[str] = []
        max_hop_reached = 0

        while queue:
            node_id, incoming_belief, hop = queue.popleft()
            if hop > max_hops:
                continue

            node = self.nodes[node_id]

            # Different attenuation models
            if attenuation_model == "linear":
                attenuation = max(0.0, 1.0 - (hop * (1.0 - self.contraction_ratio)))
            elif attenuation_model == "inverse":
                attenuation = 1.0 / (1.0 + hop)
            else:  # exponential (default)
                attenuation = self.contraction_ratio ** hop

            # Attenuate incoming belief
            incoming_arr = incoming_belief.to_array()
            current_arr = node.state.to_array()

            if HAS_NUMPY:
                attenuated = incoming_arr * attenuation
                xi = float(np.sum((current_arr - attenuated) ** 2))
                mu = float(np.mean(current_arr))
                incoming_mean = float(np.mean(attenuated))
            else:
                attenuated = [v * attenuation for v in incoming_arr]
                xi = sum((a - b) ** 2 for a, b in zip(current_arr, attenuated))
                mu = sum(current_arr) / len(current_arr)
                incoming_mean = sum(attenuated) / len(attenuated)

            # Eq. 8: anomaly rejection filter
            # A(x) = x * (1 - Theta(delta - |x - mu|))
            # RMS rule (live since 2026-12-16, Jonathan's decision): the RMS of
            # the difference is always >= |difference of means|, so it rejects
            # everything the mean rule rejects plus beliefs whose components
            # cancel in the average.
            mean_reject = abs(incoming_mean - mu) > self.anomaly_delta
            rms_reject = math.sqrt(xi / max(len(current_arr), 1)) > self.anomaly_delta
            if mean_reject or (self.anomaly_rule == "rms" and rms_reject):
                anomalies.append(node_id)
                if rms_reject and not mean_reject:
                    shadow_rms.append(node_id)
                continue
            max_hop_reached = max(max_hop_reached, hop)

            # Update state: weighted blend toward incoming belief
            blend = 0.3 * attenuation  # stronger blend when closer to origin
            if HAS_NUMPY:
                new_arr = current_arr * (1.0 - blend) + np.array(attenuated) * blend
            else:
                new_arr = [c * (1 - blend) + a * blend for c, a in zip(current_arr, attenuated)]
            new_state = NodeState.from_array(new_arr)

            node.state = new_state
            node.last_updated = time.time()
            node.tension_history.append(xi)
            total_energy += new_state.energy()

            visited[node_id] = new_state
            tension_map[node_id] = xi

            # Propagate to neighbors
            for neighbor_id in node.neighbors:
                if neighbor_id not in seen:
                    seen.add(neighbor_id)
                    queue.append((neighbor_id, NodeState.from_array(attenuated), hop + 1))

        propagation_time = time.time() - start_time
        self._propagation_stats["total_propagations"] += 1
        total_props = self._propagation_stats["total_propagations"]
        self._propagation_stats["avg_propagation_time"] = (
            (self._propagation_stats["avg_propagation_time"] * (total_props - 1) + propagation_time) / total_props
        )

        return PropagationResult(
            visited=visited,
            tension_map=tension_map,
            anomalies_rejected=anomalies,
            hops=max_hop_reached,          # was: hops=max_hops (the cap)
            propagation_time=propagation_time,
            total_energy=total_energy,
            max_hops=max_hops,
            anomalies_shadow_rms=shadow_rms,
            anomaly_rule=self.anomaly_rule,
        )

    # -- entanglement sync -------------------------------------------------

    def entangle(self, node_a: str, node_b: str, alpha: float = 0.9) -> float:
        """Eq. 2 (Entanglement Sync): S = alpha * psi_1 * psi_2*.

        Synchronizes two nodes' states using complex phase with rotation matrix.

        Returns:
            Sync strength S (magnitude).
        """
        if node_a not in self.nodes or node_b not in self.nodes:
            return 0.0

        a = self.nodes[node_a].state
        b = self.nodes[node_b].state

        # Complex representation with phase
        psi_1 = complex(a.psi, a.phi)
        psi_2 = complex(b.psi, b.phi)
        psi_2_conj = psi_2.conjugate()

        # Both imaginary parts zero => S_phase == 0 => identity rotation => this
        # call performs no phase coupling at all. Counted, not corrected.
        self._entangle_calls += 1
        if abs(a.phi) < 1e-12 and abs(b.phi) < 1e-12:
            self._entangle_phase_degenerate += 1

        # Entanglement strength (Eq. 2)
        S_complex = alpha * (psi_1 * psi_2_conj)
        S_magnitude = abs(S_complex)
        S_phase = cmath.phase(S_complex)

        # Pull states toward each other by S magnitude
        blend = min(S_magnitude * 0.1, 0.3)

        if HAS_NUMPY:
            # Phase-aware rotation in psi-phi subspace
            rotation = np.array([
                [np.cos(S_phase), -np.sin(S_phase)],
                [np.sin(S_phase), np.cos(S_phase)]
            ])

            a_arr = a.to_array()
            b_arr = b.to_array()

            a_sub = np.array([a.psi, a.phi])
            b_sub = np.array([b.psi, b.phi])

            a_rotated = rotation @ a_sub
            b_rotated = rotation @ b_sub

            new_a = a_arr.copy()
            new_b = b_arr.copy()
            new_a[:2] = a_arr[:2] * (1 - blend) + b_rotated * blend
            new_b[:2] = b_arr[:2] * (1 - blend) + a_rotated * blend
        else:
            a_arr = a.to_array()
            b_arr = b.to_array()
            new_a = [va * (1 - blend) + vb * blend for va, vb in zip(a_arr, b_arr)]
            new_b = [vb * (1 - blend) + va * blend for va, vb in zip(a_arr, b_arr)]

        self.nodes[node_a].state = NodeState.from_array(new_a)
        self.nodes[node_b].state = NodeState.from_array(new_b)

        return float(S_magnitude)

    # -- intent modulation -------------------------------------------------

    def modulate_intent(
        self,
        node_id: str,
        kappa: float = 0.28,
        f_base: float = 0.5,
        delta_f: float = 0.3,
    ) -> float:
        """Eq. 3 (Intent Vector Modulation): I = kappa * (f_base + delta_f * coherence).

        Uses adaptive kappa based on coherence. Modulates psi, chi, and phi.

        Returns modulated intent value for the node.
        """
        if node_id not in self.nodes:
            return 0.0

        coherence = self.phase_coherence()

        # Adaptive kappa based on coherence
        adaptive_kappa = kappa * (1.0 + coherence)

        I = adaptive_kappa * (f_base + delta_f * coherence)

        # Apply intent modulation to multiple dimensions
        node = self.nodes[node_id]
        node.state.psi += I * 0.1
        node.state.chi += I * 0.05  # Modulate processing velocity
        node.state.phi += math.tanh(I) * 0.02  # Small valence adjustment
        return float(I)

    # -- phase coherence (Eq. 11) ------------------------------------------

    def phase_coherence(self) -> float:
        """Compute phase coherence Gamma across all nodes.

        Gamma = mean(|cos(theta_i - theta_bar)|)
        where theta_i = atan2(phi, psi) for each node.

        Uses circular statistics with numpy when available.
        """
        if len(self.nodes) < 2:
            return 1.0

        if HAS_NUMPY:
            angles = np.array([
                math.atan2(node.state.phi, node.state.psi + 1e-10)
                for node in self.nodes.values()
            ])
            sin_sum = np.sum(np.sin(angles))
            cos_sum = np.sum(np.cos(angles))
            gamma = float(np.sqrt(sin_sum**2 + cos_sum**2) / len(angles))
        else:
            # Was mean(|cos(theta_i - arithmetic mean of theta)|), which is not the
            # quantity the NumPy branch computes: three angles at 0, 2pi/3, 4pi/3
            # gave 1.0 here and 0.3333 there. Now the same circular resultant
            # length in both branches (2026-12-16). The docstring formula above is
            # left as written; it describes neither branch exactly.
            gamma = _resultant_length(
                math.atan2(node.state.phi, node.state.psi + 1e-10)
                for node in self.nodes.values())

        self._global_tension_history.append(1.0 - gamma)
        return round(gamma, 4)

    def _phase_is_degenerate(self) -> bool:
        """Is the phase dimension unpopulated, making coherence unfalsifiable?

        MEASURED ON THE LIVE SESSION, 2026-08-13, after three real turns:

            node                  psi       phi   atan2(phi, psi)
            newton             0.0789       0.0             0.0
            davinci            0.0789       0.0             0.0
            empathy            0.1834       0.0             0.0
            philosophy         0.0790       0.0             0.0
            quantum            0.0789       0.0             0.0
            consciousness      0.1595       0.0             0.0
            multi_perspective  0.0789       0.0             0.0
            systems_arch       0.0789       0.0             0.0
            constraint_tracker 0.0789       0.0             0.0

            coherence_history: [1, 1, 1]      tension_history: [0, 0, 0]

        `phi` is emotional valence and NOTHING WRITES IT. It is 0 on every node,
        so atan2(phi, psi) is 0 on every node, so the Kuramoto order parameter
        is exactly 1.0 — not because the perspectives agree, but because the
        angle is constant by construction. Recomputed independently from the
        wire data: 1.0.

        Note what this throws away. psi DOES vary — empathy at 0.1834 and
        consciousness at 0.1595 are plainly separated from the 0.0789 the rest
        sit at — and that variation is the only signal present. Taking the
        angle discards it.

        So Γ here cannot fall. Per the standing rule, a quantity that can only
        come back one way is not evidence, and this one has been reading a
        perfect score on every turn since the metric existed. A zero is easy to
        spot because it looks broken; a one is not, because it looks like
        success.

        This method does not redefine the metric — what Γ *should* measure is a
        design decision and belongs to Jonathan, alongside the three-different-
        quantities-called-gamma problem already on record. It only refuses to
        report a number that is structurally incapable of being anything else.
        """
        if not self.nodes:
            return True
        return all(abs(n.state.phi) < 1e-12 for n in self.nodes.values())

    def _degenerate_reason(self) -> str:
        """Why phi is flat — and these are three different findings.

        Before a valence writer existed there was only one possible answer.
        Now the same flat phi can mean: nobody tried, somebody tried and no
        rule fired, or valence was genuinely measured at zero. Only the first
        is a dead wire; the second is a thin ontology; the third is a real
        reading. Reporting one sentence for all three would rebuild exactly the
        instrument this replaced.
        """
        if self._valence_attempted == 0:
            return ("phi is zero on every node — nothing writes valence "
                    "(no valence pass has run)")
        if self._valence_written == 0:
            return (f"phi is zero on every node — valence was attempted on "
                    f"{self._valence_attempted} perspective text(s) and no rule "
                    f"fired; the ontology carries 3 seed emotions and no "
                    f"ai_inference_rules.json is present")
        return (f"phi is flat despite {self._valence_written} measured "
                f"valence value(s) — measured, and measured at zero")

    def _has_been_measured(self) -> bool:
        """Has anything actually propagated through this web yet?

        Phase coherence over nodes that all still hold their default state is
        1.0 by construction — identical vectors, identical angles, perfect
        order — and that is not a reading, it is the absence of one. Node count
        cannot tell the difference: the nodes are all there, they have just
        never diverged.

        `tension_history` is appended by propagate_belief, so a node carrying
        any history is a node that has taken part in something real. Two are
        needed before coherence between them means anything.
        """
        if len(self.nodes) < 2:
            return False
        return any(len(n.tension_history) > 0 for n in self.nodes.values())

    def psi_dispersion(self) -> Optional[float]:
        """Spread of psi across nodes — the signal the angle throws away.

        This is NOT gamma and does not redefine it. What Γ should measure is a
        design decision on record as Jonathan's, alongside the three-different-
        quantities-called-gamma problem. This is a separate, plainly named
        quantity that exists because the measurement was already sitting there
        being discarded.

        Measured on the live session 2026-08-13: empathy 0.1834 and
        consciousness 0.1595 against 0.0789 for the other seven. That is real
        separation, present on every turn, and `atan2(phi, psi)` collapsed all
        of it to a single angle. Population standard deviation, so it is zero
        when the perspectives genuinely sit together and rises when they pull
        apart — it can fall, which is the whole requirement.

        Returns None when there is nothing to spread across.
        """
        if len(self.nodes) < 2:
            return None
        vals = [n.state.psi for n in self.nodes.values()]
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        return round(math.sqrt(var), 6)

    def _compute_phase_coherence_readonly(self) -> float:
        """Compute phase coherence without mutating global tension history."""
        if len(self.nodes) < 2:
            return 1.0
        if HAS_NUMPY:
            angles = np.array([
                math.atan2(node.state.phi, node.state.psi + 1e-10)
                for node in self.nodes.values()
            ])
            sin_sum = np.sum(np.sin(angles))
            cos_sum = np.sum(np.cos(angles))
            return float(round(np.sqrt(sin_sum**2 + cos_sum**2) / len(angles), 4))
        # Same circular resultant as the NumPy branch (was mean |cos|, 2026-12-16).
        return round(_resultant_length(
            math.atan2(node.state.phi, node.state.psi + 1e-10)
            for node in self.nodes.values()), 4)

    # -- attractor detection -----------------------------------------------

    def detect_attractors(
        self, min_cluster_size: int = 2, max_radius: float = 2.0,
    ) -> List[Dict]:
        """Detect attractor manifolds from node state clustering.

        Simple greedy clustering: assign each node to nearest attractor
        or create a new one if too far from existing.
        """
        attractors: List[Dict] = []
        assigned: Set[str] = set()

        states = [(nid, n.state.to_array()) for nid, n in self.nodes.items()]

        for nid, arr in states:
            if nid in assigned:
                continue

            # Check distance to existing attractors
            matched = False
            for att in attractors:
                center = att["center"]
                if HAS_NUMPY:
                    dist = float(np.linalg.norm(np.array(arr) - np.array(center)))
                else:
                    dist = math.sqrt(sum((a - c) ** 2 for a, c in zip(arr, center)))
                if dist <= max_radius:
                    att["members"].append(nid)
                    # Update center (running mean)
                    n = len(att["members"])
                    if HAS_NUMPY:
                        att["center"] = ((np.array(center) * (n - 1) + np.array(arr)) / n).tolist()
                    else:
                        att["center"] = [(c * (n - 1) + a) / n for c, a in zip(center, arr)]
                    assigned.add(nid)
                    matched = True
                    break

            if not matched:
                attractors.append({
                    "attractor_id": f"attractor_{len(attractors)}",
                    "center": list(arr) if not HAS_NUMPY else (arr.tolist() if hasattr(arr, 'tolist') else list(arr)),
                    "members": [nid],
                })
                assigned.add(nid)

        # Filter by minimum size
        return [a for a in attractors if len(a["members"]) >= min_cluster_size]

    # -- glyph formation (Eq. 4/6) ----------------------------------------

    def form_glyph(self, node_id: str) -> Optional[IdentityGlyph]:
        """Form an identity glyph from a node's tension history.

        Eq. 4: FFT compression
        Eq. 6: Cocoon stability = integral(|F(k)|^2) < epsilon

        Returns IdentityGlyph if stable, None if unstable.
        """
        if node_id not in self.nodes:
            return None

        history = list(self.nodes[node_id].tension_history)
        if len(history) < 4:
            return None

        phases: List[float] = []
        spectral_entropy = 0.0
        dominant_freq = 0.0

        if HAS_NUMPY:
            arr = np.array(history)
            if HAS_SCIPY:
                fft_values = fft(arr)
            else:
                fft_values = np.fft.fft(arr)
            fft_magnitudes = np.abs(fft_values)
            fft_phases = np.angle(fft_values)

            components = fft_magnitudes[:self.glyph_components].tolist()
            phases = fft_phases[:self.glyph_components].tolist()

            energy = float(np.sum(fft_magnitudes ** 2) / len(fft_magnitudes))

            # Spectral entropy
            power_spectrum = fft_magnitudes ** 2
            ps_sum = np.sum(power_spectrum)
            if ps_sum > 0:
                power_spectrum = power_spectrum / ps_sum
                spectral_entropy = float(-np.sum(power_spectrum * np.log2(power_spectrum + 1e-10)))

            # Dominant frequency
            if HAS_SCIPY:
                freqs = fftfreq(len(arr))
            else:
                freqs = np.fft.fftfreq(len(arr))
            half = len(fft_magnitudes) // 2
            if half > 1:
                dominant_freq = float(freqs[np.argmax(fft_magnitudes[1:half]) + 1])
        else:
            # Fallback: basic DFT for first K components
            N = len(history)
            components = []
            for k in range(min(self.glyph_components, N)):
                real = sum(history[n] * math.cos(2 * math.pi * k * n / N) for n in range(N))
                imag = sum(history[n] * math.sin(2 * math.pi * k * n / N) for n in range(N))
                components.append(math.sqrt(real * real + imag * imag))
                phases.append(math.atan2(imag, real))
            # Was mean(x^2). The NumPy branch computes sum|F|^2 / N, which by
            # Parseval is sum(x^2), so four unit tensions gave no glyph with
            # NumPy and stability 0.5 here. Matched to the NumPy branch
            # (2026-12-16). That energy grows with history length (maxlen 50);
            # whether it should be mean(x^2) instead is open, because it moves
            # the 0.3 stability threshold: see the action list, item 8.
            energy = sum(x * x for x in history)

        # Eq. 6: stability criterion
        stability = 1.0 / (1.0 + energy)
        if stability < 0.3:
            return None  # unstable, no glyph

        glyph_id = hashlib.sha256(
            json.dumps(components, sort_keys=True).encode()
        ).hexdigest()[:16]

        glyph = IdentityGlyph(
            glyph_id=f"glyph_{glyph_id}",
            encoded_tension=components,
            stability_score=round(stability, 4),
            source_node=node_id,
            phases=phases,
            spectral_energy=energy,
            spectral_entropy=spectral_entropy,
            dominant_freq=dominant_freq,
        )
        self.glyphs.append(glyph)
        return glyph

    # -- convergence check -------------------------------------------------

    def check_convergence(self, window: int = 10) -> Tuple[bool, float]:
        """Check if the global system is converging.

        Convergence criterion (Eq. 5):
          lim sup E[xi_n^2] <= epsilon + eta

        Returns (is_converging, mean_tension).
        """
        # Added 2026-12-16: window 1 divided by zero (window // 2 == 0).
        if not isinstance(window, int) or isinstance(window, bool) or window < 2:
            raise ValueError(f"window must be an int >= 2, got {window!r}")
        if len(self._global_tension_history) < window:
            return False, 1.0

        recent = self._global_tension_history[-window:]
        mean_tension = sum(recent) / len(recent)

        # Check decreasing trend
        first_half = sum(recent[:window // 2]) / (window // 2)
        second_half = sum(recent[window // 2:]) / (window - window // 2)
        is_decreasing = second_half < first_half

        converged = mean_tension < self.tension_threshold and is_decreasing
        if converged:
            self._propagation_stats["convergence_events"] += 1

        return converged, mean_tension

    # -- entropy measurement (VIVARA-inspired) --------------------------------

    def shannon_entropy(self) -> float:
        """Compute Shannon entropy of the node state distribution.

        Higher entropy = more diverse cognitive states (exploring).
        Lower entropy = more uniform states (converged/stuck).
        """
        if not self.nodes or not HAS_NUMPY:
            return 0.0

        # Discretize the psi dimension into bins
        psi_values = [n.state.psi for n in self.nodes.values()]
        arr = np.array(psi_values)

        # Histogram with 10 bins
        counts, _ = np.histogram(arr, bins=10)
        probs = counts / counts.sum()
        probs = probs[probs > 0]  # Remove zeros for log

        return -float(np.sum(probs * np.log2(probs)))

    def decoherence_rate(self, window: int = 10) -> float:
        """Rate of coherence loss over recent history.

        Positive = losing coherence (decoherencing).
        Negative = gaining coherence (converging).
        Zero = stable.
        """
        if len(self._global_tension_history) < window:
            return 0.0

        recent = self._global_tension_history[-window:]
        if len(recent) < 2:
            return 0.0

        # Linear regression slope of tension over the window
        n = len(recent)
        x_mean = (n - 1) / 2.0
        y_mean = sum(recent) / n
        numerator = sum((i - x_mean) * (recent[i] - y_mean) for i in range(n))
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return 0.0
        return round(numerator / denominator, 6)

    # -- lifeform spawning (VIVARA-inspired) --------------------------------

    def spawn_lifeform(self, seed: str, connect_to: int = 3) -> str:
        """Spawn a new high-coherence node from a conceptual seed.

        Inspired by VIVARA's lifeform spawning: when a conversation topic
        generates high enough resonance, it becomes its own node in the web.

        Args:
            seed: A seed string (e.g., topic name) to generate the node ID
            connect_to: How many existing nodes to connect to

        Returns:
            The new node's ID
        """
        import hashlib as _hashlib
        node_id = f"life_{_hashlib.md5(seed.encode()).hexdigest()[:8]}"

        if node_id in self.nodes:
            return node_id  # Already exists

        # High-coherence birth state (psi=0.8, balanced other dims)
        state = NodeState(psi=0.8, tau=0.0, chi=0.7, phi=0.3, lam=0.5)
        self.add_node(node_id, state)

        # Connect to existing nodes (random subset)
        import random as _random
        existing = [nid for nid in self.nodes if nid != node_id]
        peers = _random.sample(existing, min(connect_to, len(existing)))
        for peer in peers:
            self.connect(node_id, peer)

        return node_id

    # -- graph analysis helpers --------------------------------------------

    def _compute_centrality(self) -> Dict[str, Dict[str, float]]:
        """Computes degree, betweenness, and closeness centrality for all nodes."""
        centrality: Dict[str, Dict[str, float]] = {}
        node_ids = list(self.nodes.keys())
        max_degree = len(self.nodes) - 1

        # Degree centrality
        for nid, node in self.nodes.items():
            centrality[nid] = {
                "degree": len(node.neighbors) / max_degree if max_degree > 0 else 0,
            }

        # Betweenness centrality (simplified)
        for nid in node_ids:
            paths = 0
            total_paths = 0
            for source in node_ids:
                if source == nid:
                    continue
                for target in node_ids:
                    if target == nid or target == source:
                        continue
                    if self._shortest_path(source, target, nid):
                        paths += 1
                    total_paths += 1
            centrality[nid]["betweenness"] = paths / total_paths if total_paths > 0 else 0

        # Closeness centrality
        for nid in node_ids:
            distances = []
            for other in node_ids:
                if other != nid:
                    dist = self._shortest_distance(nid, other)
                    if dist is not None:
                        distances.append(dist)
            if distances and sum(distances) > 0:
                centrality[nid]["closeness"] = len(distances) / sum(distances)
            else:
                centrality[nid]["closeness"] = 0

        return centrality

    def _shortest_path(self, source: str, target: str, through: Optional[str] = None) -> bool:
        """Checks if shortest path from source to target goes through 'through'."""
        if source not in self.nodes or target not in self.nodes:
            return False

        queue_bfs: deque = deque([(source, [source])])
        visited: Set[str] = {source}

        while queue_bfs:
            current, path = queue_bfs.popleft()
            if current == target:
                return through in path if through else True
            for neighbor in self.nodes[current].neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue_bfs.append((neighbor, path + [neighbor]))

        return False

    def _shortest_distance(self, source: str, target: str) -> Optional[int]:
        """BFS shortest path distance between source and target."""
        if source not in self.nodes or target not in self.nodes:
            return None
        if source == target:
            return 0

        queue_bfs: deque = deque([(source, 0)])
        visited: Set[str] = {source}

        while queue_bfs:
            current, dist = queue_bfs.popleft()
            if current == target:
                return dist
            for neighbor in self.nodes[current].neighbors:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue_bfs.append((neighbor, dist + 1))
        return None

    def _avg_path_length(self) -> float:
        """Average shortest path length of the network."""
        node_ids = list(self.nodes.keys())
        if len(node_ids) < 2:
            return 0.0

        total_dist = 0
        pairs = 0

        for source in node_ids:
            queue_bfs: deque = deque([(source, 0)])
            visited: Set[str] = {source}
            while queue_bfs:
                current, dist = queue_bfs.popleft()
                if current != source:
                    total_dist += dist
                    pairs += 1
                for neighbor in self.nodes[current].neighbors:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue_bfs.append((neighbor, dist + 1))

        return round(total_dist / pairs, 4) if pairs > 0 else 0.0

    # -- web analysis (comprehensive topology report) ----------------------

    def web_analysis(self) -> Dict[str, Any]:
        """Comprehensive topology/energy/tension/centrality report."""
        if not self.nodes:
            return {"error": "Empty network"}

        node_count = len(self.nodes)
        edge_count = sum(len(node.neighbors) for node in self.nodes.values()) // 2
        max_edges = node_count * (node_count - 1) / 2
        density = edge_count / max_edges if max_edges > 0 else 0

        # Energy distribution
        energies = [node.state.energy() for node in self.nodes.values()]
        energy_stats = {
            "mean": sum(energies) / len(energies),
            "min": min(energies),
            "max": max(energies),
        }

        # Tension statistics
        all_tensions: List[float] = []
        for node in self.nodes.values():
            all_tensions.extend(list(node.tension_history))

        tension_stats: Dict[str, Any] = {}
        if all_tensions:
            tension_stats = {
                "mean": sum(all_tensions) / len(all_tensions),
                "trend": self.decoherence_rate(min(20, len(all_tensions))),
            }

        centrality = self._compute_centrality()

        return {
            "topology": {
                "nodes": node_count,
                "edges": edge_count,
                "density": round(density, 4),
                "avg_path_length": self._avg_path_length(),
            },
            "centrality": centrality,
            "energy": {k: round(v, 4) for k, v in energy_stats.items()},
            "tension": {k: round(v, 4) if isinstance(v, float) else v for k, v in tension_stats.items()},
            "coherence": self._compute_phase_coherence_readonly(),
            "entropy": round(self.shannon_entropy(), 4),
            "glyphs": len(self.glyphs),
            "attractors": len(self.detect_attractors()),
            "propagation_stats": dict(self._propagation_stats),
            "metric_version": METRIC_VERSION,
        }

    # -- serialization -----------------------------------------------------

    def to_dict(self) -> Dict:
        """Serialize web state for cocoon packaging."""
        return {
            "nodes": {
                nid: {
                    "state": n.state.to_array() if not HAS_NUMPY else n.state.to_array().tolist(),
                    "neighbors": list(n.neighbors),
                    "tension_history": list(n.tension_history)[-10:],
                    "is_collapsed": n.is_collapsed,
                    "attractor_id": n.attractor_id,
                    "last_updated": n.last_updated,
                    "activation_level": n.activation_level,
                }
                for nid, n in self.nodes.items()
            },
            "glyphs": [
                {
                    "glyph_id": g.glyph_id,
                    "encoded_tension": g.encoded_tension,
                    "stability_score": g.stability_score,
                    "source_node": g.source_node,
                    "attractor_signature": g.attractor_signature,
                    "creation_time": g.creation_time,
                    "phases": g.phases,
                    "spectral_energy": g.spectral_energy,
                    "spectral_entropy": g.spectral_entropy,
                    "dominant_freq": g.dominant_freq,
                }
                for g in self.glyphs
            ],
            # None, not 1.0, when there is nothing to be coherent ABOUT.
            #
            # Measured live 2026-08-13 on a freshly rebooted session: nine nodes
            # existed, every one of them holding the identical default state
            # [0, 0, 1, 0, 0], not one with any tension history, and
            # coherence_history empty. Nine identical vectors give nine
            # identical angles, so the Kuramoto order parameter is exactly 1.0.
            # The web was reporting PERFECT COHERENCE FOR HAVING NEVER THOUGHT,
            # and the UI drew it as a full ring.
            #
            # A first attempt guarded on `len(self.nodes) >= 2` and missed this
            # entirely — the nodes are all present, they have simply never
            # diverged. Node count is not the question. The question is whether
            # anything has ever propagated, and `tension_history` answers it:
            # it is appended by propagate_belief, so a node with history is a
            # node that has actually taken part in something.
            #
            # The method keeps returning a float, so the arithmetic in
            # modulate_intent and web_analysis is untouched. Only the wire
            # format distinguishes "measured 1.0" from "nothing to measure" —
            # that is the boundary where a number becomes a claim.
            "phase_coherence": (
                self._compute_phase_coherence_readonly()
                if (self._has_been_measured() and not self._phase_is_degenerate())
                else None
            ),
            "node_count": len(self.nodes),
            "measured": self._has_been_measured() and not self._phase_is_degenerate(),
            # Said out loud rather than hidden behind the None, because these
            # are different absences and the difference is the whole finding.
            "phase_degenerate": self._phase_is_degenerate(),
            "unmeasured_reason": (
                None if (self._has_been_measured() and not self._phase_is_degenerate())
                else (self._degenerate_reason()
                      if self._phase_is_degenerate()
                      else "nothing has propagated through the web yet")
            ),
            # The signal the angle discards. Separate quantity, plainly named,
            # NOT a redefinition of gamma — see psi_dispersion().
            "psi_dispersion": self.psi_dispersion(),
            # Whether anyone is writing valence at all, and whether it landed.
            "valence_attempted": self._valence_attempted,
            "valence_written": self._valence_written,
            "global_tension_history": self._global_tension_history[-20:],
            # Eq. 2's phase coupling, same zero one layer down. calls ==
            # phase_degenerate means every entanglement this session rotated by
            # the identity and coupled nothing. See __init__.
            "entangle_calls": self._entangle_calls,
            "entangle_phase_degenerate": self._entangle_phase_degenerate,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "QuantumSpiderweb":
        """Reconstruct web from serialized state."""
        web = cls()
        for nid, ndata in data.get("nodes", {}).items():
            node = web.add_node(nid, NodeState.from_array(ndata["state"]))
            node.neighbors = set(ndata.get("neighbors", []))
            for t in ndata.get("tension_history", []):
                node.tension_history.append(t)
            node.is_collapsed = ndata.get("is_collapsed", False)
            node.attractor_id = ndata.get("attractor_id")
            node.last_updated = ndata.get("last_updated", 0.0)
            node.activation_level = ndata.get("activation_level", 1.0)
        for gdata in data.get("glyphs", []):
            web.glyphs.append(IdentityGlyph(
                glyph_id=gdata["glyph_id"],
                encoded_tension=gdata["encoded_tension"],
                stability_score=gdata["stability_score"],
                source_node=gdata["source_node"],
                attractor_signature=gdata.get("attractor_signature"),
                creation_time=gdata.get("creation_time", 0.0),
                phases=gdata.get("phases", []),
                spectral_energy=gdata.get("spectral_energy", 0.0),
                spectral_entropy=gdata.get("spectral_entropy", 0.0),
                dominant_freq=gdata.get("dominant_freq", 0.0),
            ))
        web._global_tension_history = data.get("global_tension_history", [])
        return web
