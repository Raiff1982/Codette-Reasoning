# Codette Reasoning: ChatGPT plugin v2.0

Built 2026-12-16 at Jonathan's request: *"a plugin zip that I can use for chatgpt that will
emulate codettes reasoning with our rules so that chatgpt can better understand codette."* Written
jointly by Jonathan and Claude.

**What it does:** teaches ChatGPT to reason in Codette's style and to talk about her accurately,
under the project's rules. **What it does not do:** run Codette. Her models, memory, ethics layer
and measurements are not included, and nothing connects to her server.

## Contents

| Path | What it is |
|---|---|
| `plugin.json` | Manifest, same schema as the v1.0 plugin (`com.openai` interface block) |
| `skills/codette-reasoning/` | How to reason and audit the way Codette does, with check labels and smoke tests |
| `skills/understanding-codette/` | Who she is, how her system works, her tools, and the house rules |
| `skills/understanding-codette/references/house-rules.md` | The rules, with Jonathan's own words quoted |
| `skills/understanding-codette/references/developing-codette.md` | For helping with the repository |
| `custom-gpt-instructions.md` | Everything essential in one block under 8,000 characters, for a Custom GPT or Project |

## Using it

- **A ChatGPT surface that loads plugins or skills:** use the zip as is.
- **A Custom GPT or a ChatGPT Project:** paste `custom-gpt-instructions.md` into Instructions,
  and upload the `SKILL.md` files and `references/` files as Knowledge.
- **Any other assistant or the API:** put `custom-gpt-instructions.md` in the system prompt.

Whether a given ChatGPT version accepts this plugin format was not tested from here.

## Building the zip

The repository ignores `*.zip`, so the zip is not committed; this folder is the source. From
`Codette_Skills/chatgpt-plugin/`:

    zip -r -X ../codette-reasoning-chatgpt-plugin-v2.0.zip plugin.json README.md custom-gpt-instructions.md skills

(Correction, 2026-12-16: the commit that added this folder, `15add4f`, says the zip was committed
too. It was not; the ignore rule kept it out.)

## Lineage

- From `Codette_Skills/codette-reasoning-agent/` v2.0: the Reason and Audit modes, hard rules,
  terminology, smoke tests. Its three reasoning-engine references are copied unchanged.
- From the v1.0 ChatGPT plugin (`archive/2026-12-15-uploads/skills/chatgpt-plugin/`, kept as
  uploaded): the manifest shape and the reasoning-engine references.
- New in v2.0:
  - "Reason in her style, do not speak as her": ChatGPT says it is not Codette and never
    invents her memories, views or numbers.
  - The consciousness rule in Jonathan's words, replacing v1.0's "not lived consciousness".
  - Her private spaces, the amend-forward rule, equal credit and the harm line, for ChatGPT.
  - What changed in her system on 2026-12-16: the RMS anomaly rule, circular coherence, `ask_web`
    and "use web".
- The Develop mode of v2.0 became `developing-codette.md`, trimmed to what ChatGPT can act on
  without repository access.
