---
title: Due scrittori, un registro
date: 2026-12-07T18:22
task: T-126
---

# Due scrittori, un registro

Un registro di esperimento è una prova: ogni riga dice cosa ha risposto il modello a un problema. Se due processi scrivono nello stesso file, le righe si mescolano e la prova non vale più. È successo con la seconda ripetizione dell'arm base: due esecuzioni partite vicine sullo stesso `--out` hanno prodotto 238 righe per 156 problemi, con 82 problemi registrati due volte. Per fortuna i duplicati dicono quasi sempre la stessa cosa (81 su 82 hanno lo stesso esito finale), ma non è un caso su cui contare.

Il difetto era semplice: il runner apriva il file in append e si fidava del fatto di essere l'unico. Nessun controllo, nessun avviso. Due sessioni lanciate a pochi minuti di distanza hanno fatto esattamente quello che il codice permetteva.

La correzione è altrettanto semplice: prima di calibrare o chiamare il modello, `run` prende un lock esclusivo su `<out>.lock` (`fcntl.flock` non bloccante) e lo tiene finché l'esecuzione non finisce. Il secondo runner esce subito con un messaggio chiaro e non scrive niente: meglio fermarsi prima di spendere token che scoprire il pasticcio a run finito. Due test offline verificano che il secondo processo esca con codice diverso da zero e che il lock venga rilasciato alla fine, così un run successivo può ripartire.

La lezione non è sul linguaggio ma sul metodo: i log delle prove sono dati, e i dati hanno bisogno di un solo scrittore. Il lock costa dieci righe; rifare un'arm costa ore di modello e un risultato in meno.

Il caso ha anche avuto una coda curiosa: mentre scrivevo il lock, un terzo run ha finito in background i due problemi che mancavano. Il registro ora è completo, ma resta il fatto che nessuno dei tre sapeva degli altri. Da oggi il primo che arriva lo prende, gli altri si fermano.

Fonti: `experiments/tools/harness/humaneval_ab.py`, `experiments/tools/harness/test_humaneval_ab.py`, `experiments/results/EXP-002-full-base-r2.jsonl`, `TASKS.md` (T-126).
