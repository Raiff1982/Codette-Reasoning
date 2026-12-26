#!/usr/bin/env python3
"""Do Codette's adapters change anything when OpenVINO runs her? (2026-12-26)

    python openvino_backend/check_adapters_apply.py

Close Codette first: this loads the model twice, one after the other. It changes nothing: no memory, no session, no installed file. It asks one plain question
with the most likely words only, so the same setup always gives the same words:
  1. with no adapter                       2. with the adapter, exactly as backend.py attaches it
  3. with the adapter registered when the model loads, its pieces named the way OpenVINO looks for them, and at its trained strength (alpha / rank = 2)
If 2 equals 1, the adapter is being ignored. If 3 differs from 1, the repair works on this computer.

Why: on a tiny test model on CPU (OpenVINO GenAI 2025.4, 2026.2 and 2026.5) way 2 gave exactly the words of the plain model and no error. See
docs/OPENVINO_ADAPTERS_2026-12-26.md. Joint work by Jonathan and Claude.
"""
import argparse
import gc
import re
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARTS = {"attn_q": "q_proj", "attn_k": "k_proj", "attn_v": "v_proj", "attn_output": "o_proj"}
QUESTION = "Why does a heavy ball not fall faster than a light one?"


def openvino_name(name):
    """blk.3.attn_q.weight.lora_a -> base_model.model.model.layers.3.self_attn.q_proj.lora_A.weight; None if it is not one of ours."""
    m = re.fullmatch(r"blk\.(\d+)\.(attn_\w+)\.weight\.lora_([ab])", name)
    return m and f"base_model.model.model.layers.{m[1]}.self_attn.{PARTS[m[2]]}.lora_{m[3].upper()}.weight"


def verdict(plain, as_now, repaired):
    a = "IGNORED: the adapter changes nothing the way it is attached now." if as_now == plain else "WORKING: the adapter changes her words the way it is attached now."
    b = "The repair works here." if repaired != plain else "The repair changed nothing here either. Do not rely on it; report this."
    return a + "\n" + b


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=str(HERE / "llama-3.1-8b-instruct-int4"))
    p.add_argument("--adapter", default=str(HERE.parent / "behavioral_safetensors" / "newton-behavioral-lora.safetensors"))
    p.add_argument("--device", default="GPU")
    p.add_argument("--words", type=int, default=60)
    a = p.parse_args()
    import openvino_genai as ov
    from safetensors.numpy import load_file, save_file

    def ask(pipe, adapters=None):
        c = ov.GenerationConfig()
        c.max_new_tokens, c.do_sample = a.words, False
        if adapters is not None:
            c.adapters = adapters
        return str(pipe.generate(f"<|begin_of_text|><|start_header_id|>user<|end_header_id|>\n\n{QUESTION}<|eot_id|><|start_header_id|>assistant<|end_header_id|>\n\n", c))

    print("OpenVINO GenAI", ov.__version__, "on", a.device, "\nLoading (1 of 2)...", flush=True)
    pipe = ov.LLMPipeline(a.model, a.device)
    plain = ask(pipe)
    as_now = ask(pipe, ov.AdapterConfig(ov.Adapter(a.adapter)))
    del pipe
    gc.collect()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        fixed = Path(d) / "adapter.safetensors"
        save_file({openvino_name(k) or k: v for k, v in load_file(a.adapter).items()}, str(fixed))
        print("Loading (2 of 2)...", flush=True)
        ad = ov.Adapter(str(fixed))
        pipe = ov.LLMPipeline(a.model, a.device, adapters=ov.AdapterConfig(ad, 2.0))
        repaired = ask(pipe, ov.AdapterConfig(ad, 2.0))
        del pipe, ad
        gc.collect()
    for title, text in (("1. NO ADAPTER", plain), ("2. AS ATTACHED NOW", as_now), ("3. REPAIRED", repaired)):
        print(f"\n--- {title}\n{text}")
    print("\n=== " + verdict(plain, as_now, repaired))


if __name__ == "__main__":
    main()
