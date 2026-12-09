---
title: Ritentativi alla cieca
date: 2026-12-09T07:53
task: T-118
---

# Ritentativi alla cieca

Nell'esperimento sul feedback "nudo" il modello non riceve i messaggi del compilatore: sa solo che il controllo visibile è fallito e riprova. La seconda ripetizione dell'arm Aleph, 156 problemi di HumanEval, ha appena finito. Il numero che salta all'occhio è una sessione sola, `HumanEval_92_any_int`: cinque tentativi, 1.633.367 token, il 26% di tutta l'arm, e alla fine la risposta resta sbagliata. Non è un errore del runner. La sessione ha lavorato davvero: nei turni 4 e 5 ha riletto più di un milione di token dalla cache, cioè ha ricaricato la conversazione molte volte, e ogni volta ha prodotto una nuova versione del programma.

Il confronto con l'arm a diagnostica completa della stessa ripetizione è meno drammatico di quanto il numero suggerisca. La mediana per sessione è ferma (16.197 token contro 16.049), il passaggio finale scende di 1,3 punti (95,5% contro 96,8%), i token per problema risolto salgono del 50% ma scendono a +11% togliendo quella singola sessione. Nella prima ripetizione il calo era di 2,6 punti e l'arm era più lento; qui i ritentativi sono persino meno numerosi (11 sessioni con più di un turno contro 12 dell'arm completa). Il segno è coerente, la dimensione cambia da ripetizione a ripetizione.

C'è una lezione di misura, la stessa che avevamo visto con la sessione da 956.556 token dell'arm base: i totali di token su 156 sessioni sono dominati da una coda lunga. Se si guarda solo il rapporto finale, un caso estremo può far sembrare che il feedback nudo costi il doppio; guardando la mediana e la distribuzione, il costo tipico è quasi identico. Per la tesi dell'esperimento la domanda vera è se il modello, senza diagnostica, sbaglia di più: finora il calo è sotto la soglia di cinque punti, e la risposta definitiva arriva dal confronto a tre ripetizioni con il controllo Python.

Per questo non cambiamo il runner e non mettiamo un tetto ai passi: tagliare la coda cambierebbe la misura, non il fenomeno. La coda va invece registrata e raccontata come tale.

Fonti: `experiments/results/EXP-005-bare-aleph-r2.jsonl`, `experiments/devprobe/r2report.py`, `inbox/2026-12-09T07-53-T-118.md`.
