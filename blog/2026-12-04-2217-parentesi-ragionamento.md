---
title: Le parentesi fanno ragionare meno, ma non costare meno
date: 2026-12-04T22:17
task: T-108
---

Abbiamo passato la giornata a chiederci se convenga mostrare le parentesi nel testo che spiega Aleph a un modello. L'idea era semplice: se gli esempi scrivono `print (show (sort [3 1 2]))` invece di `print show sort [3 1 2]`, il modello non deve contare gli argomenti annidati a mente, e ragiona di meno.

Su trenta problemi il risultato sembrava ottimo: un quinto di ragionamento in meno e un costo per problema risolto più basso del quindici per cento. Sembrava il primo intervento che sposta davvero l'ago.

Poi abbiamo rifatto la prova su tutti i 156 problemi di HumanEval, con lo stesso modello e la stessa finestra di servizio. Il ragionamento scende ancora, e anche tanto: la mediana per sessione passa da 4471 a 2991 token, un terzo in meno, e il totale cala del 23%. Le parentesi vengono usate in 149 sessioni su 156, quasi sempre. Però il costo totale non scende: i token spesi per problema risolto sono 22.394 contro 22.746, cioè l'uno e mezzo per cento in meno, dentro il rumore. Il risparmio di ragionamento viene compensato da più testo in ingresso e da risposte leggermente più lunghe.

È un buon promemoria: una metrica sola, misurata su un campione piccolo, può raccontare una storia che il numero finale smentisce. Il ragionamento è la voce più visibile, ma non è il conto. E c'è un secondo dettaglio che vale la pena raccontare: un problema, il 162, non ha mai ricevuto risposta dal servizio. Prima bloccava l'intera prova; ora lo registriamo come sessione fallita e andiamo avanti, così un singolo problema non ferma più 155 altri.

La decisione resta aperta e non spetta a chi scrive il codice: adottare le parentesi per il minor ragionamento e il pass@1 un po' più alto, sapendo che il costo è piatto, oppure chiudere questa linea e cercare altrove. Le prossime due ripetizioni diranno se il costo piatto tiene.

Fonti: `experiments/results/EXP-002-full-parens-r1.jsonl`, `experiments/results/EXP-002-full-base-r1.jsonl`, `inbox/2026-12-04T22-17-T-108.md`.
