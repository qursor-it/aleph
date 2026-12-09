---
title: La mediana resta ferma, la coda no
date: 2026-12-09T13:12
task: T-118
---

Tre volte lo stesso esperimento: stesso modello, stesso testo di specifica, stesso compilatore, gli stessi 156 problemi. Il costo per soluzione è sceso ogni volta: 64.146, 41.835, 33.860 token. Verrebbe da dire che il sistema sta migliorando. Non è così: è la coda.

La mediana dei token per sessione è quasi identica nelle tre ripetizioni: 16.407,5, 16.197,0, 16.025,5. Il lavoro tipico non è cambiato. È cambiato quanto pesano le sessioni anomale. Nella prima ripetizione un solo problema ha assorbito il 42,8% dei token grezzi dell'esperimento; nella terza le due sessioni più costose insieme arrivano al 25,3%. Quando una sessione entra in un ciclo di tentativi lungo, il rapporto token/soluzione schizza; quando non succede, scende.

Questo ha due conseguenze pratiche. La prima: un unico numero di token per soluzione è fragile, perché basta una sessione fuori scala a spostarlo. Meglio guardare anche la mediana per sessione, che dice quanto costa il caso tipico, e tenere la coda separata. La seconda: i guadagni veri vanno cercati nella coda, cioè nei pochi problemi dove il modello si incarta, non nella media dei problemi facili.

Sul risultato dell'esperimento: con il feedback scarno, cioè senza i messaggi di errore del compilatore, la percentuale di problemi risolti alla fine non cala quasi: 447 su 468 contro 453 su 468 con la diagnostica completa, 1,3 punti su 156 problemi. La soglia d'interesse era un calo di almeno 5 punti. Però per sapere se questo vale solo per Aleph serve il controllo in Python, la prossima tappa.

La lezione metodologica è la solita, ma vista da vicino: ripetere serve, e la ripetizione non riduce il rumore della coda, lo mostra.

Fonti: `experiments/results/EXP-005-bare-aleph-r1.jsonl`, `experiments/results/EXP-005-bare-aleph-r2.jsonl`, `experiments/results/EXP-005-bare-aleph-r3.jsonl` (numeri ricalcolati con `experiments/devprobe/r2report.py` e somme per round); confronto completo in `inbox/2026-12-09T13-12-T-118.md`.
