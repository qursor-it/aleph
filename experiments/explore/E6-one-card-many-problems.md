---
id: E6
title: One card, many problems in the same conversation
status: promoted
branch: agent/loop-parens
---

**Hypothesis.** Today every problem opens a fresh conversation that starts again from the language card. A real agent works in one long session. If the model solves several problems in a row in the same conversation, with the card given once, it should reason less on later problems because it has already worked out how Aleph is written. In billed cost reasoning is 82% of an Aleph session (output-priced, while cached input is almost free), so a drop in reasoning matters more than the card it saves.

**Origin.** The owner's question of 5 Dec 2026 ("once the model has the spec, why give it again? let it solve the problems together"), and researcher B's earlier proposal to compare the same problem as first or fifth of a session.

**Work.** `humaneval_ab.py run --batch N`: problems are grouped N at a time in one conversation; the first message carries the card, the following ones only "Next problem" and the prompt; feedback rounds stay in the same conversation. Records carry `batch`, `chunk` and `position`. Offline test: the card is sent once per conversation.

**Measure.** The 30 sampled problems x aleph x 3 reps with `--batch 10` (three conversations of ten problems per rep), and in the same window 30 x 3 fresh sessions (`--batch 1`) as baseline. Python with `--batch 10` and fresh as a control, to tell a language-learning effect from a generic long-conversation effect. Report: billed cost per solved problem (DeepSeek V4.1 Flash prices: cached input 0.003, new input 0.15, reasoning and output 0.60 USD per million) and tokens per solved, pass@1 and final, and reasoning by position in the conversation (1 to 10).

**Abandon if** billed cost per solved problem in Aleph does not fall by at least 15% against fresh sessions, or problems solved within five rounds drop by more than 3 points.

**Cost.** Four runs of 90 sessions; harness change done.

## Outcome

**Run (7 Dec 2026; 186 sessions in the iteration that was then aborted, 10:05–11:24 UTC, and 174 in the resume, 11:15–13:43 UTC).** 30 sampled problems (`experiments/devprobe/sample30.txt`) x 3 reps x {aleph, python} x {`--batch 10`, fresh}. Model `opencode:opencode-go/deepseek-v4.1-flash`, `--overhead 8623`, thinking on, 5 rounds, T-102 compiler (`target/debug/aleph`, 4 Dec 09:06; `compiler/` unchanged since `0313712`). Logs `experiments/results/EXP-002-e6-{aleph,python}-{batch,fresh}.jsonl`: 90 sessions each, 0 error sessions, all `llms_sha256=7b2ae6d7381731af` (`llms.txt`) and `overhead=8623`. Batch records carry `batch=10`, `chunk` 0–2 and `position` 0–9 (three conversations of ten per rep). The aleph logs mix `commit=0ad4b7b` (rep 1 and the first 6 fresh rep-2 sessions) and `commit=dc21905` (the rest); those commits touched only `loop/run.sh`, docs, logs and tasks, not `compiler/`, `llms.txt` or `sample30.txt`.

Raw input = input + cache read + cache write (overhead not subtracted). Net tokens/solved = (net input + output + reasoning) / final passes, as the harness reports it. Billed cost = sum of each round's `usage.cost`; recomputing it from the token counts with the card's prices (cached input 0.003, new input 0.15, reasoning and output 0.60 USD per million) matches every round exactly. Median reasoning is per session, summed over its rounds.

| arm | n | pass@1 | final | rounds/session | median reasoning | tokens/solved (net) | USD/solved | median wall |
|---|---|---|---|---|---|---|---|---|
| aleph batch | 90 | 81/90 = 90.0% | 89/90 = 98.9% | 1.144 | 2,090 | 32,544 | 0.0032 | 37.8 s |
| aleph fresh | 90 | 82/90 = 91.1% | 89/90 = 98.9% | 1.089 | 3,622 | 13,131 | 0.0051 | 50.1 s |
| python batch | 90 | 87/90 = 96.7% | 88/90 = 97.8% | 1.011 | 68 | 3,494 | 0.0005 | 10.1 s |
| python fresh | 90 | 90/90 = 100% | 90/90 = 100% | 1.000 | 123 | 704 | 0.0009 | 10.8 s |

Deltas (batch vs fresh, same 30 problems, 10,000-resample paired bootstrap over problems):

| comparison | tokens/solved | USD/solved | pass@1 | final |
|---|---|---|---|---|
| aleph | +147.8% (ratio 2.478, CI [1.714, 3.724]) | **-38.2%** (ratio 0.618, CI [0.516, 0.752]) | -1.1 pts (CI [-6.7, +4.4]) | 0.0 pts (CI [0.0, 0.0]) |
| python | +396.0% (ratio 4.960, CI [3.551, 7.043]) | -47.4% (ratio 0.526, CI [0.397, 0.707]) | -3.3 pts (CI [-7.8, 0.0]) | -2.2 pts (CI [-5.6, 0.0]) |

Median reasoning per session: aleph batch 2,090 vs fresh 3,622 (ratio 0.577, CI [0.374, 0.889]); python 68 vs 123 (ratio 0.553, CI [0.344, 0.851]). The Aleph bill is $0.2814 batch vs $0.4555 fresh: new input $0.0660 vs $0.1315, cache read $0.0090 vs $0.0021, output $0.0163 vs $0.0175, reasoning $0.1901 vs $0.3044. Reasoning is 67.5% of the batch bill and 66.8% of the fresh bill.

Aleph batch reasoning by position in the conversation (median session reasoning, n=9 at every position): 1: 3,001; 2: 4,273; 3: 2,093; 4: 3,925; 5: 1,993; 6: 9,955; 7: 3,778; 8: 566; 9: 354; 10: 1,114. The raw positions are confounded with problem difficulty (each position holds the same three problems across the 3 chunks), so the same table divided by the fresh-arm median for the same problem is: 1: 1.67; 2: 0.52; 3: 0.56; 4: 0.64; 5: 0.45; 6: 0.58; 7: 0.49; 8: 0.33; 9: 0.30; 10: 0.33. Python control: 1: 1.15; 2: 0.63; 3: 0.00; 4: 0.36; 5: 0.23; 6: 0.49; 7: 2.19; 8: 0.84; 9: 0.30; 10: 0.25. So the later problems do reason less (roughly a third of fresh by position 8–10), but the drop is not monotonic and the first problem costs more than a fresh one.

The only final failure in both Aleph arms is `HumanEval_39_prime_fib` rep 1, which is why the final-pass difference is exactly 0. Per-rep pass@1 drifts: aleph batch 25/30, 27/30, 29/30; aleph fresh 28/30, 25/30, 29/30; python batch 30/30, 29/30, 28/30; python fresh 30/30, 30/30, 30/30.

**Criteria checked.** The card's rule: abandon if billed cost per solved in Aleph does not fall by at least 15%, or problems solved within five rounds drop by more than 3 points. Billed cost per solved fell 38.2% with a 95% interval of -48.4% to -24.8%, and final pass is equal (89/90 both), so the card's own abandon criterion does not fire. The exploration README's promotion gate is different: promote to 156 x 3 only if tokens/solved (raw input + output + reasoning) fall by more than 15%; they rose 147.8% because the growing conversation is re-read every turn, even though cached input is priced at almost nothing. The two rules point in opposite directions here; status, promotion and any follow-up are left to the orchestrator.

**Promoted (orchestrator, 7 Dec 2026).** Numbers re-checked from the four logs. Aleph, batch of 10 against fresh, billed USD per solved: $0.00316 against $0.00512, ratio 0.618, paired bootstrap over the 30 problems [0.515, 0.751]; solved within five rounds 89/90 in both arms. Both parts of the abandon rule are passed. Raw tokens per solved rise 148%, because later turns re-read the conversation from the cache, which is billed at 0.003 USD/M; this run is promoted on billed cost under the README rule of 5 Dec, and the disagreement stays on record. Python falls by about the same share (ratio 0.526), so the batch makes both languages cheaper and does not narrow Aleph's gap: Aleph/Python per solved is 6.4x in batch and 5.5x fresh. Confirmation: T-125, all 156 problems, one rep, the four arms.

**Confirmation (T-131, 8 Dec 2026).** Four 156-problem arms, one rep, analysed offline by `experiments/devprobe/e6confirm.py` (17 offline tests, 10,000-resample paired bootstrap over problems, seed 0) from the logs `experiments/results/EXP-002-e6-156-{aleph,python}-{batch,fresh}.jsonl`:

| arm | n | pass@1 | final | rounds/session | median reasoning | tokens/solved | USD/solved |
|---|---|---|---|---|---|---|---|
| aleph batch | 156 | 90.4% | 151/156 = 96.8% | 1.096 | 2,265.5 | 33,639 | 0.0034 |
| aleph fresh | 156 | 86.5% | 151/156 = 96.8% | 1.122 | 4,310 | 12,846 | 0.0050 |
| python batch | 156 | 98.7% | 153/156 = 98.1% | 1.013 | 101.5 | 4,837 | 0.0006 |
| python fresh | 156 | 99.4% | 153/156 = 98.1% | 1.013 | 134 | 1,027 | 0.0011 |

Batch vs fresh over 156 problems: aleph USD/solved ratio 0.668 [0.549, 0.813] (-33.2%), tokens/solved 2.619 [2.057, 3.358] (+161.9%), median reasoning 0.526 [0.413, 0.672] (-47.4%), pass@1 +3.9 points [-1.9, +10.3], final 0.0 [-2.6, +2.6]; python USD/solved 0.560 [0.451, 0.679] (-44.0%), tokens 4.710 [3.486, 6.706] (+371.0%), median reasoning 0.757 [0.582, 0.915] (-24.2%), final 0.0 [-1.9, +1.9]. Aleph/Python per solved: USD 5.513 [4.156, 7.291] batch and 4.625 [3.800, 5.605] fresh; tokens 6.954 [5.770, 8.447] and 12.508 [8.804, 18.021]. Aleph batch reasoning by position 1-10 (median, and ratio to the same problem fresh): 5,068 (1.31); 3,031 (0.98); 2,307 (0.75); 3,100 (0.52); 2,703 (0.60); 1,662.5 (0.31); 1,720 (0.43); 1,522 (0.42); 892 (0.45); 1,203 (0.34). The card's abandon rule does not fire at n=156 (USD/solved -33.2%, final equal); the recorded cost matches the card's prices in every round. The Python control falls by a larger cost share than Aleph (-44.0% vs -33.2%), so batching widens Aleph's relative cost from 4.6x to 5.5x Python per solved. Full tables and intervals: `inbox/2026-12-08T04-10-T-131.md`.

**Confirmed (orchestrator, 8 Dec 2026).** Billed USD per solved recomputed independently from the four logs (first record per problem, prices cached 0.003 / new input 0.15 / output and reasoning 0.60 USD/M): $0.00337 batch vs $0.00505 fresh for Aleph, ratio 0.668 [0.549, 0.815] with a separate bootstrap; Python $0.00061 vs $0.00109. Same as T-131. E6 stays promoted: batching saves money in both languages and loses nothing in final pass, but it does not narrow the gap to Python (4.6x fresh, 5.5x batch, billed USD per solved). The Python first-over-final anomaly comes from HumanEval examples that are wrong in the prompt (`median` expects 15.0; `sort_array`, `generate_integers`): a correct first answer fails the visible example and the retry follows the wrong example.
