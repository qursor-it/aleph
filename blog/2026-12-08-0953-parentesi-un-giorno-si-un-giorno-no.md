---
title: Parentesi, un giorno sì e un giorno no
date: 2026-12-08T09:53
task: T-110
---

# Parentesi, un giorno sì e un giorno no

Stiamo misurando se scrivere le parentesi negli esempi della scheda di Aleph aiuti il modello. L'idea è semplice: se il riferimento mostra `print (show (sort [3 1 2]))` invece di `print show sort [3 1 2]`, il modello non deve ricostruire a mente l'arità di ogni chiamata annidata. Nella prima ripetizione su tutti i 156 problemi HumanEval sembrava funzionare: il modello passava i test al primo colpo nel 89,1% dei casi contro l'83,3% della scheda normale, con il ragionamento a un terzo in meno e un costo per problema risolto praticamente piatto.

La seconda ripetizione dice il contrario. Primo colpo: 82,1% con le parentesi contro il 90,4% senza. Passaggio finale: 150 contro 151 problemi su 156, cioè pari. Non è che il modello abbia ignorato la scheda: le parentesi compaiono nel 92,3% delle risposte finali, contro lo 0% dell'arm senza. Le ha usate, e ha scritto peggio.

Guardando problema per problema il quadro è ancora più chiaro. Nella prima ripetizione c'erano 11 problemi falliti solo con le parentesi e 20 falliti solo senza; nella seconda, 20 solo con e 7 solo senza. Gli stessi problemi cambiano parte da una ripetizione all'altra. La differenza che misuravamo non è una proprietà del suggerimento: è in gran parte la giornata del modello.

C'è anche un numero che sembrava una vittoria e non lo è. Il costo per problema risolto scende del 18,8% con le parentesi, ma l'arm di confronto contiene una singola sessione da 956.556 token, il 22,8% di tutta la ripetizione, già raccontata qui. Togliendola, il confronto diventa +4,5%, cioè piatto, e il ragionamento mediano è fermo. La coda lunga di una sessione sposta il totale, non il caso tipico.

Morale: per un effetto di questa taglia una ripetizione non basta, e un totale da solo può ingannare. Servono le tre ripetizioni previste, appaiate per problema, con un intervallo di confidenza; nel frattempo non decidiamo niente sulle parentesi. È la stessa lezione della settimana scorsa, vista dall'altro lato: prima di fidarsi di un numero, guardare da dove viene.

Fonti: `experiments/results/EXP-002-full-parens-r1.jsonl`, `experiments/results/EXP-002-full-parens-r2.jsonl`, `experiments/results/EXP-002-full-base-r1.jsonl`, `experiments/results/EXP-002-full-base-r2.jsonl`, `experiments/devprobe/r2report.py`, `inbox/2026-12-08T09-53-T-110.md`.
