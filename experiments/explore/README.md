# Explorations

One card per path, written before any measurement. A card is not changed after its run starts; results and decisions are appended under **Outcome**. Plan: "Aleph — strade nuove: piano di esplorazione" (owner, 4 Dec 2026).

Rules for every path:
- First round: the 30 sampled problems (`experiments/devprobe/sample30.txt`) x aleph x 3 reps, with a baseline run in the same time window.
- Promote to 156 x 3 only if tokens per solved problem (raw input + output + reasoning) fall by more than 15% with no loss of problems solved within five rounds.
- Since 5 Dec 2026 the primary cost metric is billed USD per solved problem (see the `in-soldi-non-in-token` post); the 15% gate applies to billed cost, and tokens per solved are always reported next to it. A path whose tokens and dollars disagree is promoted on dollars and the disagreement is written in its Outcome.
- Abandon if the 95% interval of the change includes zero and the point gain is under 10%, or on the card's own criterion.
- One branch per path, `agent/explore-<id>`, from the leading branch; reviewed work is merged into the leading branch before its measurement.
- Status values: proposed, building, running, closed, promoted.
