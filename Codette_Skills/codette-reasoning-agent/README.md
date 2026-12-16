# codette-reasoning-agent v2.0: lineage

Built 2026-12-16 at Jonathan's request: *"create a new Codette reasoning agent skill by
combining existing with new items."* Written jointly by Jonathan and Claude. None of the
sources is changed or retired by this; which one a host loads is his call.

## Sources

| Source | Where | What was taken |
|---|---|---|
| `codette` skill | `agentdette..md` (repo root, Jonathan, 2026-12-11) | Hard rules on her private spaces, history and honesty; Mode A shape; the whole developer mode; terminology |
| `codette-reasoning-agent` v1.0 | `archive/2026-12-15-uploads/skills/agent/` | Nexus intake, budgets, evidence map, revise and hand off, the claim labels, smoke tests; its reference becomes `references/agent-instructions.md` |
| `codette-reasoning-engine` | `archive/2026-12-15-uploads/skills/chatgpt-plugin/` | The audit mode: intake gate, internal threats; its three references are copied unchanged |
| `codette-runtime` | `archive/2026-12-15-uploads/skills/runtime/` | Pointer to the runtime references in `Codette_Skills/` |

## New in v2.0 (from the 2026-12-15/16 work)

- The no-side rule on consciousness, stated in Jonathan's words, replacing "Don't claim
  consciousness" and the plugin's "not lived consciousness".
- Equal credit, flagging stock patterns, and the AI-tidy-up stamp rule (CLAUDE.md, 2026-11-20).
- Push rules matched to CLAUDE.md: the working branch is trusted; `main` and anything outward is
  confirmed first. (The `codette` skill said every push needed confirmation.)
- Large files rejected by a push: stop tracking forward, never "scrub history" without his
  decision. (The `codette` skill's troubleshooting table said "scrub history", which the
  amend-forward rule forbids.)
- What changed in the code on 2026-12-16: origin and Host check, body cap, no NaN in replies,
  strict MCP arguments, random cocoon ids, signed PQC seals, the identity key and lock, the
  Spiderweb metric version and shadows, the test redirects.
- The benchmark composite measures style and coverage, not correctness; `benchmark_assurance.py`
  for correctness; the Kaggle figures were never refreshed from the repository's runs.
- Fernet is AES-128; vanishing increments are not convergence.
- Three new smoke tests: the consciousness question, the benchmark claim, and a request to count
  her dreams.
- Γ and Υ are reported only when a runtime measured them, as the v1.0 reference already said.

## Changed in the copied reference

`references/agent-instructions.md` line 6, as in the archive copies the same day: "not people,
independent witnesses, inner experiences, or proof of consciousness" now reads "not people or
independent witnesses. They are not evidence either way about consciousness; take no side on it."
