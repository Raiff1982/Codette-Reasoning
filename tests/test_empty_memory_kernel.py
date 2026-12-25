"""An empty memory kernel is present, not missing (2026-12-25).

LivingMemoryKernelV2 has __len__, so `if kernel:` is False while it is empty. A
fresh copy therefore never stored its first memory.
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "inference"))

from reasoning_forge import antibodies as A
from reasoning_forge.forge_engine import ForgeEngine
from reasoning_forge.living_memory_v2 import LivingMemoryKernelV2


def _fresh():
    kernel = LivingMemoryKernelV2()
    assert len(kernel) == 0 and not kernel      # the trap itself
    return kernel, ForgeEngine(living_memory=kernel)


def test_debate_path_stores_the_first_memory():
    kernel, forge = _fresh()
    forge.forge_with_debate("Why does ice float on water?")
    assert len(kernel) >= 1


def test_single_path_stores_the_first_memory():
    kernel, forge = _fresh()
    forge.forge_single("Why does ice float on water?")
    assert len(kernel) >= 1


def test_an_empty_kernel_still_gets_memory_weighting():
    _, forge = _fresh()
    assert forge.memory_weighting is not None


def test_bridge_wires_an_empty_kernel(monkeypatch):
    import codette_forge_bridge as B
    kernel, forge = _fresh()
    monkeypatch.setattr(B, "ForgeEngine", lambda **_: forge)

    class Orchestrator:
        wired = None

        def set_memory_kernel(self, k):
            self.wired = k

    bridge = B.CodetteForgeBridge.__new__(B.CodetteForgeBridge)
    bridge.orchestrator, bridge.verbose = Orchestrator(), False
    bridge._init_phase6()
    assert bridge.orchestrator.wired is kernel


BAD = """
class Store:
    def __len__(self):
        return 0
class Forge:
    def __init__(self):
        built = Store.load({})
        self.store = built
    def a(self):
        if self.store:
            return 1
    def b(self, forge):
        if getattr(forge, 'store', None) and forge:
            return 1
"""


def test_antibody_catches_the_shape_and_not_the_fix():
    def leads(code):
        return A.detect_empty_read_as_absent([A.Source("m.py", code, ast.parse(code))])
    assert [l.line for l in leads(BAD)] == [10, 13]
    fixed = BAD.replace("if self.store:", "if self.store is not None:").replace(
        "'store', None) and", "'store', None) is not None and")
    assert leads(fixed) == []
    assert leads(BAD.replace("def __len__", "def __bool__")) == []


def test_presence_checks_on_the_live_path_stay_fixed():
    """The forge, the bridge's wiring and the server ask `is not None`."""
    sources = [A.Source(r, t, ast.parse(t)) for r in (
        "reasoning_forge/living_memory_v2.py", "reasoning_forge/forge_engine.py",
        "inference/codette_server.py", "inference/codette_forge_bridge.py")
        for t in [(ROOT / r).read_text(encoding="utf-8")]]
    found = [l for l in A.detect_empty_read_as_absent(sources)
             if "memory_kernel" in l.note or "living_memory" in l.note or "'_kernel'" in l.note]
    assert found == [], [l.as_dict() for l in found]
