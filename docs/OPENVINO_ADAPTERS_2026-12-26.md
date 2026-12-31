# Codette's adapters may not be reaching her when she runs on OpenVINO (found 2026-12-26)

**Not yet confirmed on Jonathan's computer.** Tested on a tiny random Llama, on CPU, where the right answer is known exactly, with OpenVINO GenAI 2025.4, 2026.2 and
2026.5. 24 words each, always the most likely word. All three versions gave the same table.

| How the adapter is attached | Words that match the plain model | Words that match the adapter |
|---|---|---|
| As `backend.py` and the deploy script do it now | 24 of 24 | 0 |
| Only the names repaired | 24 of 24 | 0 |
| Only registered when the model loads | 24 of 24 | 0 |
| Both, at strength 1 | 0 | 1 |
| **Both, at strength 2** | 0 | **24 of 24** |

**Three separate causes, and none of them raises an error:**
1. **Names.** Our files call the pieces `blk.0.attn_q.weight.lora_a`. OpenVINO looks for `...q_proj.lora_A.weight` and skips what it does not recognise.
2. **Registration.** The model must be told about adapters when it loads. `LLMPipeline(model, device)` without them ignores any given later.
3. **Strength.** The files carry no alpha, so OpenVINO uses 1. The adapters were trained at alpha 32 / rank 16 = 2.

If it holds on his computer, every perspective there has been the plain Llama model with that perspective's instructions, since the OpenVINO backend arrived in July 2026.
Her instructions, memory and safety code do not depend on adapters. Results measured through OpenVINO that compare adapters would need a note.

**Row order:** OpenVINO expects the original order, so `deploy_v4_adapters.py` is right for it. `convert_adapters.py` starts from GGUF files, whose `q` and `k` rows are
reordered, and does not put them back.

**Check it:** close Codette, then `python openvino_backend/check_adapters_apply.py`. The backend has not been changed: a repair would change how she speaks, so that is
Jonathan's decision, after the check.

---

## Amended 2026-12-31: confirmed on Jonathan's computer, and repaired

He ran the check. With Newton attached the old way the answer was word for word the plain model's; repaired, it changed. So the paragraph above that
begins "If it holds on his computer" holds: her voices there have been the plain model with each voice's instructions. Only Newton was asked; the other
files go through the same code.

**The repair** (`openvino_backend/ov_adapters.py`, used by `backend.py`): a copy of each file with the names OpenVINO looks for, one voice registered when the
model loads, and strength 32 / 16 = 2, which is what the configs of all 43 trained adapters on the Hub say. Blends get the same strength. The installed files
are not changed. `CODETTE_OV_VOICES=0` goes back to the old way.

**Row order:** each file is recognised by a fingerprint of the trained originals, in either order, and put back if it is in llama.cpp's. One that is not
recognised is used as it is, and the log says its order is unknown.

**Tested** with `backend.py` itself on the tiny model, CPU: one voice 24 of 24 words exact, no voice 24 of 24 plain, switching back and forth, and a blend of
two opposite voices cancelling to plain. The old way gave 24 of 24 plain. **Not yet tested:** her full model on his GPU through `backend.py`, and what it does
to speed and memory there. `openvino_backend/voices_before_after.py` shows each voice before and after.

**Later the same day, his GPU, through `backend.py`:** all 8 main voices were recognised as the trained originals and all 8 changed the answer (one question
each). The 8 answers took 56 s with the voices and 64 s without. Constraint Tracker and Orchestrator had their rows put back. Newton's answer had more wrong
in it with its training than without: it credited the law of universal gravitation to Galileo and said the balls differ in the distance they cover. One answer,
so it may be chance; Newton needs a factual check.
