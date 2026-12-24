#!/usr/bin/env python3
"""Free Kaggle run: train the Codette LoRA on Qwen4-35B-A3B. Added 2026-12-24.

RUN 2026-12-24 by Jonathan on Kaggle, start to finish (docs/START_HERE.md has the numbers).
As first written: NOT YET RUN. The data steps are tested (tests/test_qwen4_training.py); the GPU steps
follow Unsloth's published recipe but have not been executed by us.

HOW TO RUN (free, no Hugging Face credits):
  1. Kaggle -> New Notebook. Accelerator: GPU T4 x2. Internet: ON.
  2. Add-ons -> Secrets -> HF_TOKEN = a token that can write to HUB_REPO.
     (Without it the run still trains; the files stay in the notebook's Output.)
  3. Paste this whole file into one cell. "Save Version" -> "Save & Run All".
  4. It opens a PULL REQUEST on the Hub repository. Nothing on the main branch changes
     until you merge it. (The pull request itself is public, like the repository.)

If it stops at MAX_HOURS: start a new version with the previous Output added as an input
and RESUME_FROM set to its checkpoint folder.

Stock, from https://unsloth.ai/docs/models/qwen4/train : the loader, target modules, batch
1 x 4, adamw_8bit, weight decay, offload_layers="auto", UNSLOTH_FP16_INIT_SCALE.
Chosen for her: rank 16 / alpha 32 / lr 1e-4 (as for the v4 voices); three epochs, not
five, because one adapter now holds every voice (a judgement, not a measurement); thinking
OFF, because her examples hold answers and no reasoning traces, and training them as
"thinking" turns would teach her to skip thinking.
The experts stay frozen: they do not fit in training on a T4.
"""
import hashlib, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

DATA_COMMIT = "f43040875272a7f5a731a685ea2499200b833ddb"
DATA_URL = "https://raw.githubusercontent.com/Raiff1982/Codette-Reasoning/{}/dataset_engine/qwen4/{}"
DATA_SHA256 = {
    "train.jsonl": "889ee6a8d9370479875e1dc14d4cd8b95167671a525ed7c313dc3a95cd6b1567",
    "eval.jsonl": "43ac8e7954bf684813e00c99ec60b91f76f58e2a7c1cb39aa4b03ec27c1546c5",
}
BASE = "Qwen/Qwen4-35B-A3B"
GGUF_REPO = "unsloth/Qwen4-35B-A3B-GGUF"
QUANT = "UD-Q4_K_XL"            # if host RAM runs out, use "UD-Q3_K_XL"
HUB_REPO = "Raiff1982/Codette-Qwen4-35B-A3B-Codette-LoRA"
WORK = Path("/kaggle/working")
RESUME_FROM = None              # e.g. "/kaggle/input/<previous-output>/run/checkpoint-120"
MAX_HOURS = 8.0                 # training stops and saves here
MAX_LEN, EPOCHS, LR, RANK, ALPHA, GRAD_ACCUM, SEED = 1024, 3, 1e-4, 16, 32, 4, 3407
TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "in_proj_qkv", "in_proj_z", "out_proj"]


def fetch_data(folder):
    out = {}
    for name, want in DATA_SHA256.items():
        raw = urllib.request.urlopen(DATA_URL.format(DATA_COMMIT, name), timeout=60).read()
        got = hashlib.sha256(raw).hexdigest()
        if got != want:
            raise SystemExit(f"{name}: sha256 {got} is not the reviewed file ({want})")
        (Path(folder) / name).write_bytes(raw)
        out[name.split(".")[0]] = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l]
    return out


def _ids(tok, messages, generation):
    enc = tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=generation,
                                  return_dict=True, reasoning_effort="off")["input_ids"]
    if hasattr(enc, "tolist"):
        enc = enc.tolist()
    return enc[0] if enc and isinstance(enc[0], list) else enc


def encode(tok, messages, max_len=MAX_LEN):
    """Token ids, with loss only on her answer. Refuses rather than cutting her text."""
    prompt, full = _ids(tok, messages[:-1], True), _ids(tok, messages, False)
    if full[:len(prompt)] != prompt or len(full) <= len(prompt):
        raise ValueError("the prompt is not a prefix of the conversation; masking would be wrong")
    if len(full) > max_len:
        raise ValueError(f"{len(full)} tokens is over {max_len}; raise MAX_LEN, do not truncate")
    return {"input_ids": full, "labels": [-100] * len(prompt) + full[len(prompt):]}


def finite(x):
    return isinstance(x, (int, float)) and x == x and abs(x) != float("inf")


def model_card(r):
    done = r["steps_done"] >= r["steps_planned"]
    status = ("Training finished." if done else
              f"PARTIAL RUN: stopped at step {r['steps_done']} of {r['steps_planned']}.")
    return f"""---
base_model: {BASE}
library_name: peft
pipeline_tag: text-generation
license: apache-2.0
datasets:
- Raiff1982/codette-training-data
tags:
- base_model:adapter:{BASE}
- lora
- unsloth
- trl
- codette
---

# Codette LoRA for Qwen4-35B-A3B

One LoRA adapter holding Codette's voices (Newton, DaVinci, Empathy, Philosophy, Quantum,
Consciousness, Multi-Perspective, Systems Architecture) on
[{BASE}](https://huggingface.co/{BASE}). The system message selects the voice. Part of
[Codette-Reasoning](https://github.com/Raiff1982/Codette-Reasoning) by Jonathan Harrison.

## Status

{status}

| | before training | after training |
|---|---|---|
| Loss on {r['eval_examples']} held-out examples | {r['eval_before']:.4f} | {r['eval_after']:.4f} |

This measures how closely the adapter follows the style of held-out examples from the same
authors. It is not a measure of reasoning or accuracy; no benchmark has been run.

## Training

- {r['train_examples']} curated examples, {r['steps_done']} steps, rank {RANK}, alpha {ALPHA},
  learning rate {LR}, loss on the answers only, thinking off.
- Adapted: attention and Gated DeltaNet projections. **The mixture-of-experts layers were
  not trained** (free Kaggle T4 GPUs). An earlier version of this card said "all attention +
  MLP projections"; that described a planned run that did not happen.
- Trained against the `{QUANT}` GGUF from {GGUF_REPO}, not the bf16 weights.
- Data: `dataset_engine/qwen4/` in the GitHub repository at commit `{DATA_COMMIT[:12]}`. Its
  manifest lists what was left out and why, including the self-generated STaR sets.
- Trained from the standard aligned base, not the UNCENSORED GGUF.

## Use

    llama-cli -m Qwen4-35B-A3B-{QUANT}-00001-of-00002.gguf --lora <file in gguf/>

PEFT weights are in the repository root. Use thinking off for the trained voices; behaviour
with thinking on was not trained or tested.
"""


def publish(folder, token):
    from huggingface_hub import HfApi
    info = HfApi(token=token).upload_folder(
        folder_path=str(folder), repo_id=HUB_REPO, create_pr=True,
        commit_message="Codette LoRA: trained adapter, GGUF adapter, measured card")
    print("\nReview and merge here:", info.pr_url)


def hf_token():
    try:
        from kaggle_secrets import UserSecretsClient
        return UserSecretsClient().get_secret("HF_TOKEN")
    except Exception:
        return os.environ.get("HF_TOKEN")


def run():
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    data = fetch_data(WORK)                      # cheap checks before a 36 GB download
    free = shutil.disk_usage(Path.home()).free / 1e9
    if free < 45:
        raise SystemExit(f"only {free:.0f} GB free for the model download; about 45 needed")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "unsloth", "unsloth_zoo",
                    "transformers>=5.18", "gguf>=0.17.0", "tiktoken"], check=True)
    os.environ["UNSLOTH_FP16_INIT_SCALE"] = "8192"   # must be set before importing unsloth
    from unsloth import FastLanguageModel
    import torch
    from datasets import Dataset
    from transformers import TrainerCallback
    from trl import SFTConfig, SFTTrainer
    if not torch.cuda.is_available():
        raise SystemExit("no GPU: choose accelerator GPU T4 x2")

    model, tok = FastLanguageModel.from_pretrained(
        model_name=GGUF_REPO, gguf_file=f"{QUANT}/Qwen4-35B-A3B-{QUANT}-00001-of-00002.gguf",
        gguf_packed=True, offload_layers="auto", max_seq_length=MAX_LEN)
    sets = {k: Dataset.from_list([encode(tok, r["messages"]) for r in v]) for k, v in data.items()}
    first = sets["train"][0]
    print("LOSS IS ON:", repr(tok.decode([t for t in first["labels"] if t != -100])[:300]))

    model = FastLanguageModel.get_peft_model(
        model, r=RANK, target_modules=TARGETS, lora_alpha=ALPHA, lora_dropout=0, bias="none",
        use_gradient_checkpointing="unsloth", random_state=SEED)
    model.print_trainable_parameters()

    def collate(rows):                           # batch size is 1, so nothing is padded
        assert len(rows) == 1
        ids = torch.tensor([rows[0]["input_ids"]])
        return {"input_ids": ids, "attention_mask": torch.ones_like(ids),
                "labels": torch.tensor([rows[0]["labels"]])}

    class StopInTime(TrainerCallback):
        def on_step_end(self, args, state, control, **kw):
            if time.time() - t0 > MAX_HOURS * 3600:
                print(f"MAX_HOURS reached at step {state.global_step}: saving and stopping")
                control.should_save = control.should_training_stop = True
            return control

    trainer = SFTTrainer(
        model=model, processing_class=tok, train_dataset=sets["train"], eval_dataset=sets["eval"],
        data_collator=collate, callbacks=[StopInTime()],
        args=SFTConfig(
            output_dir=str(WORK / "run"), max_length=MAX_LEN, packing=False,
            per_device_train_batch_size=1, per_device_eval_batch_size=1,
            gradient_accumulation_steps=GRAD_ACCUM, num_train_epochs=EPOCHS, learning_rate=LR,
            warmup_steps=5, optim="adamw_8bit", weight_decay=0.001, logging_steps=1, seed=SEED,
            save_strategy="steps", save_steps=20, save_total_limit=2,
            prediction_loss_only=True, remove_unused_columns=False, report_to="none"))

    before_file = WORK / "eval_before.json"
    if RESUME_FROM:                              # the "before" number is from the first session
        before_file = Path(RESUME_FROM).parent.parent / "eval_before.json"
        before = json.loads(before_file.read_text())["eval_loss"]
    else:
        before = trainer.evaluate()["eval_loss"]
        before_file.write_text(json.dumps({"eval_loss": before}))
    print("held-out loss before:", before)
    trainer.train(resume_from_checkpoint=RESUME_FROM)

    final = WORK / "adapter"
    model.save_pretrained(str(final))            # save first; everything after can fail safely
    tok.save_pretrained(str(final))
    after = trainer.evaluate()["eval_loss"]
    print("held-out loss after:", after)
    result = {"eval_before": before, "eval_after": after, "eval_examples": len(sets["eval"]),
              "train_examples": len(sets["train"]), "steps_done": trainer.state.global_step,
              "steps_planned": trainer.state.max_steps, "hours": round((time.time() - t0) / 3600, 2),
              "quant": QUANT, "data_commit": DATA_COMMIT}
    (final / "training_results.json").write_text(json.dumps(result, indent=2))
    (final / "training_log.json").write_text(json.dumps(trainer.state.log_history, indent=1))
    if not (finite(before) and finite(after)):
        raise SystemExit("a held-out loss is not a finite number: not publishing. Files are in Output.")
    (final / "README.md").write_text(model_card(result), encoding="utf-8")
    if after >= before:
        raise SystemExit("training did not lower the held-out loss: not publishing. Files are in Output.")
    try:
        model.save_pretrained_gguf(str(final / "gguf"), tok, save_method="lora",
                                   quantization_method="q8_0")
    except Exception as e:
        print("GGUF export failed; the PEFT adapter is saved:", type(e).__name__, e)
    token = hf_token()
    if token:
        publish(final, token)
    else:
        print("No HF_TOKEN secret: the adapter is in the notebook's Output, not on the Hub.")


if __name__ == "__main__":
    run()
