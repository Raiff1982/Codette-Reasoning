"""Run from a fresh temporary runtime root, without inspecting existing memory."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

def main():
    if len(sys.argv)!=2:
        raise SystemExit("Usage: python run_native_tests.py /path/to/Codette-Reasoning-main")
    root=Path(sys.argv[1]).resolve()
    if not (root/"reasoning_forge"/"forge_engine.py").is_file():
        raise SystemExit("Not a Codette source root")
    here=Path(__file__).resolve().parent
    result_dir=here/"results"
    result_dir.mkdir(exist_ok=True)
    sys.path.insert(0,str(root))
    sys.path.insert(0,str(here))
    with tempfile.TemporaryDirectory(prefix="crce-native-test-") as tmp:
        rt=Path(tmp)
        paths={"CODETTE_RUNTIME_ROOT":rt,"CODETTE_GOVERNOR_LOG":rt/"logs/governor.log",
               "CODETTE_DREAMS_KEY":rt/"keys/dreams.key","CODETTE_KHRALEXI_DIR":rt/"khralexi",
               "CODETTE_KHRALEXI_KEY":rt/"keys/khralexi.key","CODETTE_PQC_KEY_DIR":rt/"keys/pqc",
               "CODETTE_IDENTITY_KEY":rt/"keys/identity.key"}
        for name,path in paths.items(): os.environ[name]=str(path)
        os.environ["CRCE_NATIVE_REPORT"]=str(result_dir/"native_result.json")
        previous=Path.cwd()
        os.chdir(rt)
        try:
            suite=unittest.TestSuite()
            suite.addTests(unittest.defaultTestLoader.discover(str(here/"tests"),pattern="test_crce.py"))
            suite.addTests(unittest.defaultTestLoader.discover(str(here/"tests"),pattern="test_native.py"))
            suite.addTests(unittest.defaultTestLoader.discover(str(root/"tests"),pattern="test_aegis.py"))
            outcome=unittest.TextTestRunner(verbosity=2).run(suite)
        finally:
            os.chdir(previous)
        return 0 if outcome.wasSuccessful() else 1

if __name__=="__main__": raise SystemExit(main())
