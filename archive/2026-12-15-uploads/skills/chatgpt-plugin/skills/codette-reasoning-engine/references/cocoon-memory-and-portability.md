# Cocoon Memory and Cross-AI Portability

## Cocoon Memory Schema

The original Codette runtime uses **cocoons** to carry context, tensions, and provenance forward. This plugin can draft a cocoon for the user to carry forward. It does not supply durable storage. When recording a snapshot for continuation, use this compact structure:

```yaml
cocoon:
  id: "cocoon-YYYYMMDD-topic-slug"
  summary: "Concise recap of what was established and decided"
  active_lenses: ["Newton", "Systems Architecture", "Philosophy"]
  epistemic_tension: "Key unresolved trade-off or uncertainty (or 'none')"
  trust_tags: ["grounded", "inferred", "unverified"]
  storage_status: "draft unless an authorized save is confirmed"
```

## Memory Integrity Rules

* **Down-weight degraded or unverified state**: If context was truncated, noisy, or unverified, record the limitation rather than treating stale or partial notes as settled fact.
* **Keep private/sensitive data out of portable cocoons**: Strip secrets, credentials, personal identifiers, and raw sensitive payloads before exporting a cocoon across sessions or tools.
* **Re-verify time-sensitive claims**: Treat older cocoon entries on fast-changing facts (laws, versions, prices, live status) as leads to re-check, not permanent truth.

## Using This Package in Other AI Systems

Because different AI tools load skills and instructions differently, use the matching pattern below:

* **Skill-aware assistants (supports `SKILL.md` + `references/`)**: Install the directory containing `SKILL.md` and `references/` so the assistant loads `SKILL.md` on trigger and reads `references/` on demand.
* **Single-file or custom-instruction assistants (System Prompt / Custom GPT / Project Instructions)**: Paste `SKILL.md` first, followed by the sections from `references/perspectives-and-synthesis.md`, `references/preemptive-defense-and-ethics.md`, and `references/cocoon-memory-and-portability.md`.
* **API / Agent pipelines**: Inject `SKILL.md` into the system prompt and attach the reference files as readable context or tool resources, keeping the external-threat intake gate active on every tool output.
