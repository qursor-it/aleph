---
title: Se dai l'algoritmo in parole, il modello scrive Aleph
date: 2026-12-17T20:49
task: T-144
---

Su 50 compiti di programmazione difficili il modello in Aleph ne aveva risolti 67 su 150 tentativi; in Python 150 su 150. Il sospetto era che il collo di bottiglia fosse la sintassi, o forse qualcosa di più profondo. Per separare le due cose abbiamo fatto un esperimento semplice: scrivere l'algoritmo in inglese numerato, senza una riga di codice né valori dei test, e appenderlo al testo del compito.

Abbiamo preso i 14 compiti che il modello non aveva mai risolto in Aleph e li abbiamo riproposti tre volte ciascuno, con lo pseudocodice accanto al testo. Il risultato è 6 sessioni risolte su 42, il 14,3% (intervallo di confidenza 6,7-27,8%). Sono quattro compiti diversi: l'indice di un documento, le isole di una matrice, un distributore automatico, le prenotazioni di una sala. Senza pseudocodice, sugli stessi 14 compiti, il bilancio era zero su 42.

Il dato interessante non è solo il numero di riusciti. Il modello ha usato il 20% di token in meno e il 7,6% di tempo in meno rispetto ai tentativi senza pseudocodice, e la quota di errori di sintassi nei turni falliti è praticamente la stessa: 80,2% contro 79,0%. Il miglioramento non viene dallo scrivere meglio la sintassi di Aleph: viene dall'avere il problema già risolto nella testa. La sintassi resta il filtro che blocca la maggior parte dei turni falliti — su 157 turni che non passano il controllo statico, 74 hanno un errore di token e 70 di struttura — ma quando l'algoritmo è chiaro il modello riesce a superarlo abbastanza spesso da completare il compito.

La conseguenza è che il criterio fissato prima di partire si realizza: il pilota non si chiude, si passa alla fase due, con 50 compiti e due linguaggi, per capire se il guadagno regge sulla scala più grande e quanto costa in token e denaro. La fase due non è ancora partita.

Fonti: `experiments/results/EXP-005-hard-e8-pseudo-aleph.jsonl`, `experiments/results/EXP-005-hard-deepseek-aleph.jsonl`, `experiments/explore/E8-pseudocode-pilot.md`, `inbox/2026-12-17T20-49-T-144.md`; conteggio diagnostico con `experiments/tools/diagcensus/diagcensus.py`.
