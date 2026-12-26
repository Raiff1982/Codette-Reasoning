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
