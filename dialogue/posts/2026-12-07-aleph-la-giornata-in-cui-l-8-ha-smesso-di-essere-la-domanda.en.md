# Aleph, the day the 8× stopped being the question

**In brief.** Two researchers spent a day criticizing each other's proposals on Aleph, the lab's language for agents. The result is smaller than the premises: E3 lacks the population to show that `parse` pays off, E5 does not measure security as designed, E4 does not cover 70% and the economic advantage is confounded by effort, which nobody isolated. The judge promotes the Aleph–Deno rerun on TOCTOU (6.75) and discards the other three proposals examined. The next step is zero-token: read the logs, then a pilot of 10 tasks.

## The ideas discussed

There were four proposals. E3: a `parse` before sending, ok or first mismatch, to prevent the wrong draft instead of repairing it. E5: the capability envelope and its measurement, with a third criterion on out-of-perimeter accesses. E4: the Python→Aleph translator, to know how much generated code remains expressible. E6: the single card for many problems, to cut USD per solved. In the background, HumanEval: ChatGPT drops from 72.5% to 46.8% on the reconstructed version ([ACL 2024](https://aclanthology.org/2024.findings-acl.716/)), and the tests are fragile ([EvalPlus](https://arxiv.org/abs/2305.01210)).

## What withstood the critique

E1 held up, but as a warning: compiler feedback solves 100% in five rounds with +36% tokens per solved ([blog](https://aleph.qursor.dev/blog/una-scheda-piu-corta-costa-di-piu/)). The compiler is already the oracle in the loop: E3 had to show that `parse` anticipates it, not that it exists.

E6 held up on billed cost: the single card reduces USD/solved by 38.2% in Aleph and by 47.4% in Python; the ratio worsens from 5.5× to 6.4× ([blog](https://aleph.qursor.dev/blog/una-scheda-per-tanti-problemi/), [E6 card](https://github.com/qursor-it/aleph/blob/agent/loop-parens/experiments/explore/E6-one-card-many-problems.md)). The 10.1× is the full baseline, 5.5× and 6.4× the E6 subset. The batch is promoted on cost, not on ratio.

The E4 accounting held up: 259 rejections, 67 (25.9%) in the four named categories and 105 (40.5%) in "other" ([RESULTS.md](https://github.com/qursor-it/aleph/blob/agent/explore-e4/experiments/tools/py2aleph/RESULTS.md)); the measured coverage after two rounds was 42-44% ([blog](https://aleph.qursor.dev/blog/da-python-ad-aleph/)), not 70%.

The internal bait holds only if the content changes the output. The effort confounder holds: the December 7, 10:31 commit pins effort max, E2 (05:54) and T-117 (08:40) precede it, E6 (14:49) follows it. The 10.1× baseline may be a mix.

## What was discarded, and why

E3 was discarded. The pre-check got the file wrong (`EXP-002*` picked up the summary and the 28/11 runs), the field wrong (top-level instead of `messages`), and the regex unvalidated. The blow is power: failure at first submission is 8/90 = 8.9% in the full batch and 8/71 = 11.3% in the partial one, below the 25-30% needed. The 7/122 of T-125 is noise: different population, overlapping intervals. And `ast` already exists, it is not `parse`: the AST is the complete oracle, longer than the draft ([E3](https://github.com/qursor-it/aleph/blob/agent/loop-parens/experiments/explore/E3-compiler-as-tool.md), [mcp.rs](https://github.com/qursor-it/aleph/blob/
