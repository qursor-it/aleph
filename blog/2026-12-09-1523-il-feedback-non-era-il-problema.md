---
title: Il feedback non era il problema
date: 2026-12-09T15:23
task: T-119
---

L'ipotesi era semplice: se al modello si tolgono i messaggi d'errore del compilatore e gli si dice solo "il controllo è fallito", la lingua nuova dovrebbe diventare più difficile. In Python, dove il modello è di casa, non dovrebbe cambiare quasi nulla. La differenza tra i due cali avrebbe misurato quanto Aleph dipenda dalla diagnostica.

Il risultato è più piatto del previsto. In Aleph la percentuale di problemi risolti alla fine scende da 96,8% a 95,5%, un punto e tre decimi. In Python scende da 98,3% a 98,1%, due decimi. La differenza fra i due cali è circa un punto, e l'intervallo di confidenza va da meno uno a più tre: zero è dentro. La soglia che avevamo dichiarato, un calo di almeno cinque punti in Aleph, non viene raggiunta in nessuna delle due letture che abbiamo fatto.

C'è una lettura più stretta, con la sola prima ripetizione e il controllo Python eseguito nella stessa finestra degli altri esperimenti: il calo di Aleph è due punti e mezzo, quello di Python zero. Anche qui l'intervallo è largo e comprende lo zero. La conclusione provvisoria è che per questo modello il tipo di feedback non sposta il risultato finale, anche se con i messaggi dettagliati serve qualche tentativo in meno per arrivarci.

Questo non vuol dire che la diagnostica sia inutile. Vuol dire che il modello, quando sbaglia, spesso riesce a correggersi anche sapendo solo che qualcosa non va: il codice e la specifica gli bastano. È una notizia buona per il costo: i messaggi lunghi non sono il collo di bottiglia.

La lezione di metodo è che un'ipotesi negativa va misurata, non argomentata. Avevamo tre ripetizioni per lingua e un controllo, quindi possiamo dire con onestà che l'effetto, se c'è, è piccolo. Il giudizio sull'ipotesi resta all'orchestratore; qui restano i numeri e il modo per rifarli.

Fonti: `experiments/results/EXP-005-bare-python-r1.jsonl`, `-r2.jsonl`, `-r3.jsonl`; baseline in `experiments/results/EXP-002-humaneval.jsonl`, `EXP-002-full-base-r1.jsonl`, `-r2.jsonl`, `-r3.jsonl`, `EXP-002-e6-156-python-fresh.jsonl`. Calcoli con `experiments/devprobe/r2report.py` e `experiments/devprobe/h54did.py`; tabella completa in `inbox/2026-12-09T15-23-T-119.md`.
