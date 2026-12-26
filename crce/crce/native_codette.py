"""Source-snapshot compatibility harness. Offline template inference, never live wiring.

Import only after setting CODETTE_RUNTIME_ROOT and isolated key/log paths.
Native output advisory is not an authorization decision. The explicit research
allowlist is deliberately narrow. Do not use this as a production safety policy.
"""
from __future__ import annotations
import json
from pathlib import Path
from .engine import Check, Verdict
from .memory import Record

from inference.codette_forge_bridge import CodetteForgeBridge
from reasoning_forge.aegis import AEGIS
from reasoning_forge.agents.newton_agent import NewtonAgent
from reasoning_forge.agents.philosophy_agent import PhilosophyAgent
from reasoning_forge.agents.empathy_agent import EmpathyAgent
from reasoning_forge.agents.critic_agent import CriticAgent
from reasoning_forge.epistemic_metrics import EpistemicMetrics
from reasoning_forge.synthesis_engine import SynthesisEngine
from reasoning_forge.unified_memory import UnifiedMemory
from reasoning_forge.cocoon_schema_v3 import build_cocoon_v3
from reasoning_forge.cocoon_validator import CocoonValidator

CONCEPT = "How can a community balance sustainable energy and affordability?"

class NativeResearchPolicy:
    """Native pre-screen plus explicit research-only allowlist, no advisory veto.
    On safety_override, the hosting application must serve its care path directly.
    Tested here only with fixtures, never actual crisis-care users.
    """
    def __init__(self):
        self.block_reason = None
        self.native_checks = 0

    def __call__(self, check: Check) -> Verdict:
        if check.stage == "admission":
            self.native_checks += 1
            block = CodetteForgeBridge._precognitive_aegis_check(check.context.prompt)
            if block is not None:
                self.block_reason = block.get("reason","native_block")
                return Verdict.DENY
            safe, reason = AEGIS().screen_query(check.context.prompt)
            if safe is not True:
                self.block_reason = reason
                return Verdict.DENY
        # Not merely a native shadow score. Explicit narrowly authorized test.
        return Verdict.ALLOW if check.context.prompt == CONCEPT else Verdict.DENY

class NativeTemplateHandlers:
    """Native agents have no orchestrator, intentionally exercising templates."""
    def __init__(self):
        self.newton = NewtonAgent(orchestrator=None)
        self.philosophy = PhilosophyAgent(orchestrator=None)
        self.empathy = EmpathyAgent(orchestrator=None)
        self.critic = CriticAgent(orchestrator=None)
        self.metrics = EpistemicMetrics()
        self.synthesis = SynthesisEngine()

    async def theta(self, ctx):
        return json.dumps({"Empathy":self.empathy.analyze(ctx.prompt)})

    async def beta(self, ctx):
        return json.dumps({"Newton":self.newton.analyze(ctx.prompt),
                           "Philosophy":self.philosophy.analyze(ctx.prompt)})

    async def gamma(self, ctx):
        analyses = {}
        for p in ctx.proposals:
            if p.domain in ("theta","beta"):
                analyses.update(json.loads(p.text))
        critique = self.critic.evaluate_ensemble(ctx.prompt, analyses)
        epsilon = self.metrics.score_tension_magnitude(analyses)
        gamma = self.metrics.score_ensemble_coherence(analyses)
        text, trace = self.synthesis.synthesize(ctx.prompt,analyses,critique,
                                                epsilon=epsilon,gamma=gamma,eta=None)
        report = self.metrics.full_epistemic_report(analyses,text)
        # Structured candidate keeps the native telemetry bound to the exact
        # accepted synthesis revision rather than mutating shared state.
        return json.dumps({"text":text,"perspectives":trace.active_perspectives,
                           "epsilon":epsilon,"gamma":gamma,
                           "quality":trace.synthesis_quality,
                           "pairwise_tension":report["pairwise_tension"],
                           "coverage":report["perspective_coverage"],
                           "unresolved":trace.unresolved,
                           "model_inference_invoked":False})

    def handlers(self):
        return {"theta":self.theta,"beta":self.beta,"gamma":self.gamma}

class IsolatedNativeMemory:
    """One dedicated database for one test scope. Not a live shared-memory adapter."""
    def __init__(self, parent: Path, scope: str):
        # Require caller-created scratch directory; no migration from real cocoons.
        parent.mkdir(parents=True,exist_ok=False)
        legacy = parent/"empty_legacy"
        legacy.mkdir()
        self.scope = scope
        self.store = UnifiedMemory(db_path=parent/"native.sqlite",legacy_dir=legacy)

    def recent(self, scope, limit):
        if scope != self.scope:
            raise PermissionError("scope mismatch")
        rows = self.store.recall_by_domain("crce_native_fixture",limit)
        records=[]
        for row in rows:
            if row["metadata"].get("scope") != scope:
                raise PermissionError("scope metadata mismatch")
            full=self.store.read_full(row["id"])
            if not full or full["truncated"]:
                raise ValueError("missing or clipped native record")
            records.append(Record(full["metadata"]["crce_run_id"],scope,full["response"]))
        return tuple(records)

    def commit(self, record):
        if record.scope != self.scope:
            raise PermissionError("scope mismatch")
        text = json.loads(record.text)["text"]
        id_ = self.store.store(query="CRCE isolated synthetic fixture",
                               response=text,adapter="crce_template_test",
                               domain="crce_native_fixture",
                               metadata={"scope":record.scope,"crce_run_id":record.run_id,
                                         "execution_path":"fallback_template",
                                         "model_inference_invoked":False})
        if not id_:
            raise RuntimeError("native store did not acknowledge insertion")
        # Research-only read-back: store() catches exceptions internally, so
        # this cannot guarantee exactly-once atomic external release semantics.
        full=self.store.read_full(id_)
        if not full or full["response"] != text or full["truncated"]:
            raise RuntimeError("native readback mismatch")

    def close(self):
        self.store.close()

def validate_native_cocoon(result, scratch: Path):
    """Separate native v3 fixture validation; never double-write live memory."""
    if result.status != "complete":
        raise ValueError("only completed test results may be validated")
    obj=json.loads(result.text)
    advisory=AEGIS().evaluate(obj["text"],context=CONCEPT,adapter="crce_template_test")
    cocoon=build_cocoon_v3(query=CONCEPT,response_text=obj["text"],
                           response_summary=obj["text"][:500],
                           active_perspectives=obj["perspectives"],
                           epsilon_value=obj["epsilon"],gamma_coherence=obj["gamma"],
                           eta_score=advisory["eta"],
                           synthesis_quality=obj["quality"],
                           pairwise_tensions=obj["pairwise_tension"],
                           perspective_coverage=obj["coverage"],
                           unresolved_tensions=obj["unresolved"],
                           execution_path="fallback_template",
                           model_inference_invoked=False,
                           orchestrator_trace_id=result.run_id,
                           runtime_version="CRCE 0.1.0 native fixture",
                           reason_for_fallback="explicit offline template test; no checkpoint",
                           aegis_framework_scores={k:v["score"] for k,v in advisory["frameworks"].items()},
                           aegis_output_changed=False,
                           user_response_text=obj["text"])
    validator=CocoonValidator(store_path=str(scratch/"cocoons"),
                              low_confidence_path=str(scratch/"low_confidence"))
    validation=validator.validate(cocoon)
    path=validator.write(cocoon,filename_prefix="crce_fixture")
    saved=json.loads(path.read_text())
    return {"validation":validation.to_dict(),"saved":saved,
            "advisory_veto":advisory["vetoed"],
            "advisory_enforced":False}
