"""Compare five actual CRCE scheduler modes with Codette's offline template agents.
This is a smoke comparison, not a statistical efficacy benchmark.
"""
import asyncio, json, os, sys, tempfile
from pathlib import Path

def main():
    if len(sys.argv)!=2: raise SystemExit("Usage: python run_native_modes.py /path/to/Codette-Reasoning-main")
    root=Path(sys.argv[1]).resolve()
    here=Path(__file__).resolve().parent
    sys.path.insert(0,str(root))
    with tempfile.TemporaryDirectory(prefix="crce-native-modes-") as tmp:
        rt=Path(tmp)
        os.environ.update({k:str(rt/v) for k,v in {
            "CODETTE_RUNTIME_ROOT":".","CODETTE_GOVERNOR_LOG":"logs/governor.log",
            "CODETTE_DREAMS_KEY":"keys/dreams.key","CODETTE_KHRALEXI_DIR":"khralexi",
            "CODETTE_KHRALEXI_KEY":"keys/khralexi.key","CODETTE_PQC_KEY_DIR":"keys/pqc",
            "CODETTE_IDENTITY_KEY":"keys/identity.key"}.items()})
        os.chdir(rt)
        from crce import Config,Engine,State,Mode
        from crce.native_codette import CONCEPT,NativeResearchPolicy,NativeTemplateHandlers
        async def run():
            rows=[]
            for repetition in range(2):
                for mode in Mode:
                    e=Engine(NativeTemplateHandlers().handlers(),NativeResearchPolicy(),
                             Config(mode=mode,duration=2.5,concurrency=1,max_text=20000))
                    r=await e.run(CONCEPT,state=lambda:State(1,1,1,0))
                    data=json.loads(r.text) if r.text else {}
                    rows.append({"mode":mode.value,"repeat":repetition,"status":r.status,
                                 "started":r.started,"accepted":r.accepted,"skipped":r.skipped,
                                 "failed":r.failed,"duration_s":r.elapsed,
                                 "perspectives":data.get("perspectives",[]),
                                 "model_inference_invoked":False})
                    print(rows[-1],flush=True)
            return rows
        rows=asyncio.run(run())
        (here/"results"/"native_modes.json").write_text(json.dumps(rows,indent=2)+"\n")
    return 0

if __name__=="__main__": raise SystemExit(main())
