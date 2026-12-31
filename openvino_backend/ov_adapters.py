"""Gets Codette's voices (LoRA adapters) to take effect when OpenVINO runs her.

Confirmed on Jonathan's computer on 2026-12-31 (openvino_backend/check_adapters_apply.py): attached the old way, the
Newton adapter changed nothing and nothing said so. Three causes, all silent (docs/OPENVINO_ADAPTERS_2026-12-26.md):
names OpenVINO does not look for, no adapter registered when the model loads, and strength 1 instead of the trained 2.

prepare() writes a copy with the right names into adapters_ready/ and leaves the installed file as it is. Files made by
convert_adapters.py from a .gguf can have their q and k rows in llama.cpp's order. adapter_fingerprints.json holds a
fingerprint of every trained adapter in both orders, so a file is recognised and put back if needed. One that is not
recognised is used as it is, and that is printed: its row order is then unknown.
"""
import hashlib
import json
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
READY = HERE / "adapters_ready"
ALPHA = 32          # every adapter in codette-adapters-v4 and codette-lora-adapters: alpha 32, rank 16
PARTS = {"attn_q": "q_proj", "attn_k": "k_proj", "attn_v": "v_proj", "attn_output": "o_proj"}
HEADS = {"q_proj": 32, "k_proj": 8}


def switched_on():
    """CODETTE_OV_VOICES=0 goes back to the way it was attached before 2026-12-31."""
    return os.environ.get("CODETTE_OV_VOICES", "1").strip().lower() not in ("0", "off", "false", "no")


def openvino_name(name):
    """blk.3.attn_q.weight.lora_a -> base_model.model.model.layers.3.self_attn.q_proj.lora_A.weight; None if it is not one of ours."""
    m = re.fullmatch(r"blk\.(\d+)\.(attn_\w+)\.weight\.lora_([ab])", name)
    return m and f"base_model.model.model.layers.{m[1]}.self_attn.{PARTS[m[2]]}.lora_{m[3].upper()}.weight"


def back_to_trained_order(name, rows):
    """Undo llama.cpp's row order: the inverse of to_llama_cpp_order in adapters/convert_peft_to_gguf.py."""
    heads = next((h for p, h in HEADS.items() if f".{p}.lora_B" in name), None)
    if heads is None:
        return rows
    return rows.reshape(heads, -1, 2, *rows.shape[1:]).swapaxes(1, 2).reshape(rows.shape)


def identify(tensors):
    """(which trained adapter this is, 'as_trained' or 'llama_cpp_order'), or (None, None)."""
    import numpy as np
    first = next((v for k, v in tensors.items() if ".layers.0.self_attn.q_proj.lora_B" in k), None)
    if first is None:
        return None, None
    mark = hashlib.sha256(np.ascontiguousarray(first.astype(np.float16)).tobytes()).hexdigest()[:16]
    known = json.loads((HERE / "adapter_fingerprints.json").read_text(encoding="utf-8"))
    return next(((names[mark], order) for order, names in known.items() if mark in names), (None, None))


def read(path):
    """{name: rows as float16}. Read directly, because safetensors' numpy side cannot read bfloat16 (newton-star, 2026-12-31)."""
    import struct
    import numpy as np
    out = {}
    with open(path, "rb") as f:
        size = struct.unpack("<Q", f.read(8))[0]
        header = json.loads(f.read(size))
        for name, info in header.items():
            if name == "__metadata__":
                continue
            start, end = info["data_offsets"]
            f.seek(8 + size + start)
            raw = f.read(end - start)
            if info["dtype"] == "BF16":
                rows = (np.frombuffer(raw, np.uint16).astype(np.uint32) << 16).view(np.float32)
            else:
                rows = np.frombuffer(raw, {"F16": np.float16, "F32": np.float32}[info["dtype"]])
            out[name] = rows.astype(np.float16).reshape(info["shape"])
    return out


def prepare(path):
    """(file for OpenVINO, strength, a line saying what it is)."""
    import numpy as np
    from safetensors.numpy import save_file
    path = Path(path)
    tensors = read(path)
    renamed = any(openvino_name(k) for k in tensors)
    tensors = {openvino_name(k) or k: v for k, v in tensors.items()}
    ranks = {v.shape[0] for k, v in tensors.items() if "lora_A" in k}
    if len(ranks) != 1:
        raise ValueError(f"{path.name}: no adapter pieces OpenVINO would find (ranks {sorted(ranks)})")
    trained, order = identify(tensors)
    if order == "llama_cpp_order":
        tensors = {k: back_to_trained_order(k, v) for k, v in tensors.items()}
    says = {"as_trained": f"{trained}", "llama_cpp_order": f"{trained}, rows put back in trained order",
            None: "NOT RECOGNISED, used as it is; its row order is unknown" if renamed else
                  "not one of the recorded ones, but saved as it was trained"}[order]
    READY.mkdir(exist_ok=True)
    info = path.stat()
    out = READY / f"{path.stem}.{info.st_size}-{info.st_mtime_ns}.safetensors"
    if not out.exists():
        part = out.with_suffix(".part")
        save_file({k: np.ascontiguousarray(v) for k, v in tensors.items()}, str(part))
        part.replace(out)
    return out, ALPHA / ranks.pop(), says


class Voices:
    """The adapters, ready to attach. One of them is registered when the model loads; that is enough for all of them."""

    def __init__(self, ov, paths):
        self.ov, self.adapters, self.strength = ov, {}, {}
        for name, path in paths.items():
            try:
                file, self.strength[name], says = prepare(path)
                self.adapters[name] = ov.Adapter(str(file))
                print(f"[OV] Voice {name}: {says}", flush=True)
            except Exception as e:
                print(f"[OV] VOICE {name} WILL NOT BE HEARD: {type(e).__name__}: {str(e)[:160]}", flush=True)

    def load(self, model_dir, device):
        if not self.adapters:
            return self.ov.LLMPipeline(str(model_dir), device)
        name = next(iter(self.adapters))
        return self.ov.LLMPipeline(str(model_dir), device, adapters=self.config({name: 1.0}))

    def config(self, blend):
        """An AdapterConfig for {name: share}. Empty means the plain model, and says so."""
        cfg = self.ov.AdapterConfig()
        for name, share in blend.items():
            cfg.add(self.adapters[name], share * self.strength[name])
        return cfg
