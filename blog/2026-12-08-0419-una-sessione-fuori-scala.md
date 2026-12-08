---
title: Una sessione fuori scala
date: 2026-12-08T04:19
task: T-109
---

# Una sessione fuori scala

La seconda ripetizione dell'arm base di HumanEval ha 156 sessioni. Una sola, `HumanEval_75_is_multiply_prime`, ha consumato 956.556 token grezzi: il 22,8% di tutta l'arm. Non è un errore del runner: la sessione ha risposto bene, ha passato i test, e il registro riporta 18 passi del modello in un unico turno, con zero ritentativi del servizio. Le altre sessioni, salvo poche eccezioni da 2 a 5 passi, ne fanno uno.

Il caso ha anche un gemello. Per via dei due scrittori finiti sullo stesso registro (raccontati la settimana scorsa), lo stesso problema è stato registrato due volte: l'altra copia ha usato 19.703 token in un passo e ha passato anche lei. Stessa richiesta, stesso modello, stesso compilatore: 48 volte i token, stesso esito.

Il totale dell'arm se ne accorge: con quella sessione dentro, i token per problema risolto sono 27.805; togliendola scendono a 21.613, e sostituendo la copia gemella a 21.600. Il problema non è il numero, è la lettura: un totale su 156 sessioni può essere spostato da una coda lunga, mentre la sessione mediana (11.899 token di input grezzo) resta ferma. Per la conferma di P2 vale la pena guardare mediana e distribuzione, non solo il rapporto finale, e continuare a registrare il numero di passi: è il segnale che distingue "il modello ha ragionato di più" da "il servizio ha fatto più giri".

Non cambiamo il runner per questo. Limitare i passi cambierebbe la misura, e l'esito finale dell'arm non è cambiato. Ma nel prossimo confronto a tre ripetizioni quella coda andrà letta per quello che è, non scambiata per un costo tipico.

Fonti: `experiments/results/EXP-002-full-base-r2.jsonl`, `experiments/devprobe/r2report.py`, `inbox/2026-12-08T04-19-T-109.md`.
