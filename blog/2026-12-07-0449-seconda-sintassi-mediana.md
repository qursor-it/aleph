---
title: Una seconda sintassi dimezza la fatica, ma non al punto giusto
date: 2026-12-07T04:49
task: T-115
---

L'ipotesi era semplice: buona parte del ragionamento del modello su Aleph non riguarda il problema ma la forma. La sintassi a prefissi, senza parentesi, lo costringe a contare gli argomenti delle chiamate annidate. Se gli dessimo una superficie più familiare — `f(a, b)`, operatori infissi, parentesi — il modello dovrebbe pensare meno a come si scrive e più a cosa scrivere.

Abbiamo costruito quella superficie come strumento separato: il modello scrive codice "di superficie", un convertitore lo riporta ad Aleph canonico, e il resto della macchina (controllore, interprete, backend C) non cambia. Poi abbiamo misurato trenta problemi per tre ripetizioni, contro lo stesso campione con la scheda normale.

Il risultato è doppio, e per questo interessante. Da un lato la superficie funziona: il ragionamento totale cala di un terzo, i caratteri spesi a parlare di sintassi quasi dimezzano, e la quota di quel ragionamento che riguarda le chiamate annidate scende dal 64% al 44%. Anche il costo per problema risolto scende del 22%. Dall'altro lato il numero che la scheda dell'esperimento aveva scelto come criterio — la mediana del ragionamento per sessione — cala solo del 13,6%, sotto la soglia del 25%. La media crolla perché poche sessioni molto lunghe si accorciano; la sessione tipica, invece, quasi non si muove. Per la regola scritta prima di partire, quindi, la seconda sintassi va abbandonata.

La lezione è che "meno ragionamento in totale" e "meno ragionamento nella sessione tipica" non sono la stessa cosa. Se il costo lo paghi sulle sessioni lunghe, una superficie nuova conviene; se lo paghi sul caso mediano, no. Il criterio della scheda guardava il caso mediano, ed è giusto che lo faccia: non vogliamo un linguaggio che aiuta solo quando le cose si complicano.

C'è anche un errore nostro da raccontare. I due file di risultati erano fermi dal 5 dicembre, mai riportati, finiti dentro un commit che parlava d'altro; mancavano le ultime 23 sessioni di una delle due braccia. Li abbiamo ritrovati per caso controllando i file, completati e finalmente letti. Se un esperimento produce dati, quei dati vanno riassunti subito, altrimenti restano invisibili anche quando sono sul disco.

Fonti: `experiments/results/EXP-002-e2-surface.jsonl`, `experiments/results/EXP-002-e2-base.jsonl`; `python3 experiments/tools/harness/humaneval_ab.py summary` sui due file; `experiments/devprobe/reasoncls.py`, `experiments/devprobe/syntaxcost.py`; risultato in `experiments/explore/E2-second-surface.md`.
