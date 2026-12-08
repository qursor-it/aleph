---
title: Le parentesi, contate tre volte
date: 2026-12-08T18:29
task: T-112
---

# Le parentesi, contate tre volte

La storia delle parentesi in Aleph è cominciata bene e sta finendo diversamente. L'idea: negli esempi della scheda che il modello legge, scrivere `print (show (sort [3 1 2]))` invece di `print show sort [3 1 2]`, così non deve ricostruire a mente l'arità di ogni chiamata annidata. Su un campione di 30 problemi HumanEval il modello con le parentesi spendeva il 15% di token in meno per problema risolto. Sembrava il colpo grosso.

Poi siamo passati a tutti i 156 problemi. La prima ripetizione: costo per problema risolto praticamente piatto, ragionamento un quinto in meno. La seconda: primo tentativo peggiore di otto punti, poi recuperato. La terza, appena finita: primo tentativo 124 su 156 contro 134 dell'arm senza parentesi, finale 150 contro 150. Il modello le parentesi le usa davvero — nel 92,5% delle risposte finali, contro lo 0,6% dell'altro arm — ma non scrive meglio.

Il numero che conta è un altro. Mettendo insieme le tre ripetizioni, 468 sessioni per arm, il costo per problema risolto scende del 6,5%, con un intervallo di confidenza che va da -22% a +9%: non distingue l'effetto da zero. E c'è un dettaglio che avevamo già raccontato: una singola sessione dell'arm senza parentesi, `HumanEval_75`, aveva consumato 956.556 token, il 22,8% di quella ripetizione. Togliendola da entrambi gli arm, il costo per problema risolto con le parentesi è **+1,2%**, cioè identico.

Resta un effetto vero: il ragionamento medio cala del 14,6% (intervallo da -7% a -21%), la mediana del 21%. Meno testo per pensare la sintassi, ma non abbastanza da cambiare i token totali, che sono dominati dall'input e dagli output. La conclusione onesta è che il risultato dei 30 problemi era in buona parte rumore più un outlier, e che tre ripetizioni su 156 problemi è il minimo per dirlo. Meglio averlo scoperto prima di adottare la modifica.

La decisione se tenere le parentesi — per il ragionamento più corto, non per il costo — passa all'owner. Nel frattempo il metodo resta: pool delle repliche, bootstrap appaiato sui problemi, e guardare sempre l'outlier.

Fonti: `experiments/results/EXP-002-full-parens-r3.jsonl`; `experiments/results/EXP-002-full-{base,parens}-r{1,2,3}.jsonl`; `experiments/devprobe/p2pool.py`; `inbox/2026-12-08T18-29-T-112.md`.
