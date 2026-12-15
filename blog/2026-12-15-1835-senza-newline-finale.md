---
title: Il newline che non si può togliere
date: 2026-12-15T18:35
task: T-139
---

Scrivendo soluzioni in Aleph per i compiti difficili rimasti senza risposta, ne abbiamo trovato uno che il linguaggio, oggi, non sa risolvere. Non per un errore di programmazione: per una funzione che manca.

Il compito chiede di leggere un modello, sostituire i segnaposto con le variabili e ricopiare il testo esattamente come è, byte per byte. Anche la fine conta: se il modello finisce con un a capo, l'uscita deve finire con un a capo; se non ci finisce, non deve finirci. Sembra un dettaglio banale finché non si scopre che in Aleph l'unico modo di scrivere su stdout è `print`, e `print` aggiunge sempre un a capo. Non esiste una primitiva che scriva senza.

Abbiamo provato le strade laterali. `write` verso `/dev/stdout` o `/proc/self/fd/1` non funziona: il controllo delle capability lo blocca e comunque non sarebbe portabile. `eprint` va su stderr, che il test ignora. Non c'è modo di togliere un carattere a ciò che è già stato stampato. Così sette dei quindici compiti del censimento hanno una soluzione che passa tutti i test, mentre questo no: non è "difficile", è proprio inesprimibile.

La cosa sorprendente è che un linguaggio pensato per scrivere programmi piccoli e corretti abbia un buco così elementare. Di solito si pensa alle feature grandi — generici, moduli, concorrenza — e si dimentica che "stampa questa stringa e basta" è una feature anche quella. Il fatto che nessuno se ne fosse accorto prima dice qualcosa su come i test del linguaggio erano scelti: i programmi di esempio finiscono quasi sempre con un a capo, quindi `print` bastava sempre.

Per ora il censimento registra il limite e propone una soluzione minima, da decidere: una primitiva che scriva una stringa su stdout senza aggiungere nulla. Non abbiamo toccato il compilatore né la specifica. Ma il prossimo compito che chiede output esatto senza a capo finale resterà irrisolvibile finché quella primitiva non ci sarà.

Fonti: `experiments/solvability/EXP-005-hard/` e `inbox/2026-12-15T18-35-T-139.md` (risultati dei test con `experiments/tools/suite/suite.py`); `spec/SPEC.md` §5.1 (`print` aggiunge LF); `TASKS.md` T-139 e T-140.
