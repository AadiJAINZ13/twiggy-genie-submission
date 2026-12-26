# Roman-Hindi language benchmark

Run `python -m twiggy_benchmark.language` to print a reproducible offline report. The full release gate reruns this benchmark and includes every case outcome in its JSON evidence; its Markdown summary separates supported search, rejection, refinement and exploratory coverage accuracy.

- Supported: full Plan equality, including defaults.
- Rejection: ambiguous/unsupported constraints must block without contacting a provider.
- Refinement: complete typed edit, preserved prior constraints, additive exclusions and unchanged input on rejection.
- Coverage: natural spelling and numeric variants beyond the bounded grammar; a safe rejection is reported as a miss, never as a successful parse. Wrong accepted plans fail the release gate.
- Agent: scripted tool arguments and turn-level state checked through the existing actual agent with fixture replies. No unexpected mutation or provider call permitted.

The cases are handwritten by the project authoring assistant after the original grammar was implemented, not a held-out organizer dataset or an unbiased multilingual population sample. No original competition sample, real backend catalogue data, or live model is used. Results must not be combined with the 40 official-provided local samples.
