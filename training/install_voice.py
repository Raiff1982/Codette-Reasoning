#!/usr/bin/env python3
"""Put one trained voice into Codette on this computer, and take it out again.

    python training/install_voice.py              # Consciousness v4d (Jonathan, 2026-12-31: "yes set up v4d with the fact card at home")
    python training/install_voice.py --undo       # back to the voice that was there before

Close Codette first. Downloads it from the private repository codette-adapters-v4, so this computer has to be logged in to Hugging Face. The voice that is
replaced is copied beside it first, and a second run never overwrites that copy. OpenVINO always gets the new file; llama.cpp gets it too if the gguf
package is installed.
"""
import argparse
import importlib.util
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "adapters"), str(REPO / "openvino_backend")]
HUB_REPO = "Raiff1982/codette-adapters-v4"
FILES = {"OpenVINO": ("behavioral_safetensors", "{}-behavioral-lora.safetensors"),
         "llama.cpp": ("behavioral-lora-f16-gguf", "{}-behavioral-lora-f16.gguf")}


def places(root, voice, version):
    """{engine: (the installed file, the copy of what was there before)}"""
    out = {}
    for engine, (folder, name) in FILES.items():
        live = Path(root) / folder / name.format(voice)
        out[engine] = live, live.with_name(f"{live.stem}.before_{version}{live.suffix}")
    return out


def put_in(new, live, before):
    live.parent.mkdir(parents=True, exist_ok=True)
    if live.exists() and not before.exists():
        shutil.copy2(live, before)
    part = live.with_name(live.name + ".part")
    shutil.copyfile(new, part)
    part.replace(live)


def undo(root, voice, version):
    done = []
    for engine, (live, before) in places(root, voice, version).items():
        if before.exists():
            part = live.with_name(live.name + ".part")
            shutil.copyfile(before, part)
            part.replace(live)
            done.append(engine)
    return done


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--voice", default="consciousness")
    p.add_argument("--version", default="consciousness_v4d")
    p.add_argument("--undo", action="store_true")
    a = p.parse_args()
    if a.undo:
        done = undo(REPO, a.voice, a.version)
        sys.exit(None if done and not print(f"The earlier {a.voice} voice is back for: {', '.join(done)}. Start Codette again.") else
                 "Nothing to undo: no copy of an earlier voice was found.")

    from huggingface_hub import snapshot_download
    try:
        got = Path(snapshot_download(HUB_REPO, allow_patterns=f"{a.version}/adapter_*")) / a.version
        assert (got / "adapter_model.safetensors").exists()
    except Exception as e:
        sys.exit(f"Nothing was changed. The voice could not be downloaded ({type(e).__name__}).\n"
                 f"{HUB_REPO} is private, and \"not found\" also means \"not logged in\". Log in with a token that can read it:\n"
                 f"    {sys.executable} -c \"from huggingface_hub import login; login()\"\nThen run this again.")

    import ov_adapters
    known, order = ov_adapters.identify(ov_adapters.read(got / "adapter_model.safetensors"))
    if known != f"codette-adapters-v4/{a.version}" or order != "as_trained":
        sys.exit(f"Nothing was changed. The download is not the {a.version} that was recorded (it looks like: {known}).")
    where = places(REPO, a.voice, a.version)
    put_in(got / "adapter_model.safetensors", *where["OpenVINO"])
    print(f"OpenVINO: {a.version} is in.")
    if importlib.util.find_spec("gguf"):
        from convert_peft_to_gguf import convert
        made = where["llama.cpp"][0].with_name(f"{a.version}.new.gguf")
        made.parent.mkdir(parents=True, exist_ok=True)
        convert(got, made, a.voice)
        put_in(made, *where["llama.cpp"])
        made.unlink()
        print(f"llama.cpp: {a.version} is in.")
    else:
        print("llama.cpp: not changed, the gguf package is not installed here. OpenVINO does not need it.")
    print("Start Codette. To go back: the same command with --undo.")


if __name__ == "__main__":
    main()
