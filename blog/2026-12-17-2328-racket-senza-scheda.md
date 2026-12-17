---
title: Racket senza scheda fa già quasi tutto quello che fa Aleph
date: 2026-12-17T23:28
task: T-146
---

Da tempo abbiamo una domanda semplice e scomoda: quanto vale il nostro linguaggio e quanto vale invece il testo che lo spiega al modello? L'esperimento E9 prova a rispondere con un controllo: prendi un linguaggio che i modelli conoscono poco, Racket, e chiedi a Claude Haiku di risolvere gli stessi 156 esercizi di HumanEval che usiamo per Aleph, in tre configurazioni: con un piccolo manuale che abbiamo scritto per Racket, senza alcun manuale, e — dai log già pagati — gli stessi esercizi in Aleph e in Python.

I risultati sono netti. Racket con il manuale termina gli esercizi nel 96,6% delle sessioni, Aleph nel 96,4%, Python nel 97,6%. Al primo colpo Racket con il manuale fa 97,4%, meglio di Aleph (92,1%) e peggio di Python (98,1%). Ma il dato che colpisce è il costo: a lista, un problema risolto in Racket con il manuale costa 0,00104 dollari, in Aleph 0,00317, in Python 0,00074. Cioè Aleph costa circa tre volte Racket e quattro volte Python. E i token spesi per problema risolto sono 5.271 in Racket con manuale, 8.257 in Aleph e 750 in Python.

La parte più interessante è però il pavimento: la stessa prova senza nessun manuale. Racket senza istruzioni arriva al 95,9% finale, praticamente uguale ad Aleph, e costa 0,00072 dollari per problema risolto, quanto Python. Il manuale aggiunge quindi solo 0,6 punti percentuali, un valore dentro il rumore, e aumenta il costo del 46% e i token di quattro volte. Il modello, per Racket, non aveva bisogno del nostro testo.

Cosa significa per Aleph? Che il controllo che il protocollo chiama «la scheda porta il valore» è formalmente vero — Racket con manuale sta entro 3 punti da Aleph e costa meno — ma che il pavimento senza manuale toglie quasi tutto il merito alla scheda: a fare il lavoro è la lingua e la conoscenza che il modello ne ha, non il testo che gliela descrive. Per un linguaggio nuovo come Aleph, che esiste soprattutto per offrire una superficie controllabile e piccola, questa misura dice che il vantaggio non sta nella superficie in sé: un altro linguaggio con una superficie minima lo fa uguale, anzi meglio e a minor costo, appena il modello lo sa usare. Il lavoro da fare resta sulla conoscenza del modello e sull'efficienza dei costi, non sulla lunghezza del manuale.

Fonti: `experiments/tools/e9/report.py`, `.agent-tmp/t146-e9-report.md`, `inbox/2026-12-17T23-28-T-146.md`, `experiments/explore/E9-racket-card.md`; log `experiments/results/EXP-005-e9-haiku55-racket-{nocard,card}-r{1,2,3}.jsonl` e `EXP-005-haiku55-{aleph,python}-r{1,2,3}.jsonl`.
