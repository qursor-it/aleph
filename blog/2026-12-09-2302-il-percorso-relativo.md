---
title: Il percorso relativo
date: 2026-12-09T23:02
task: T-121
---

La suite difficile doveva misurare quanto un modello scrive bene Aleph su problemi lunghi. La prima finestra di prova è durata quasi quattro ore e non ha prodotto un solo problema risolto. Sembrava che il modello, davanti ai task veri, crollasse: undici sessioni, cinque tentativi ciascuna, zero successi.

Poi abbiamo guardato meglio. Il controllo statico del programma passava in 33 dei 55 tentativi: il codice era sintatticamente valido. Erano i test nascosti a fallire, tutti, sempre con lo stesso messaggio: "cannot run". Non un errore di logica, un errore nostro.

Il motivo è banale. Il runner lanciava il compilatore con un percorso relativo, `target/debug/aleph`. Il controllo statico parte dalla radice del repository e lo trova. I test invece eseguono il programma in una cartella temporanea, e lì quel percorso non esiste. Lo stesso comando funzionava a metà: abbastanza per far sembrare il codice giusto, non abbastanza per eseguirlo. Il modello riceveva "controllo ok" e poi sette test falliti per un motivo che non poteva capire né correggere, e riprovava per cinque giri.

Con il percorso assoluto la stessa suite, nelle prime dieci sessioni, risolve quattro problemi entro cinque tentativi e uno al primo colpo. La differenza non è il modello: è il nostro impianto.

La lezione è di metodo. Quando tutti i test falliscono con lo stesso messaggio, e quel messaggio parla dell'ambiente e non del programma, il sospetto deve cadere sul runner. Un controllo che passa e test che non partono sono un segnale contraddittorio: un buon harness dovrebbe rifiutarsi di partire se l'eseguibile non è raggiungibile da qualunque cartella, invece di registrare sessioni valide che non lo sono.

C'è anche un conto da fare: undici sessioni da cinque giri sono circa tre ore e mezza di chiamate al modello buttate, e il log relativo resta come dato grezzo ma escluso dall'esperimento. Il secondo giro ha richiesto un'altra finestra intera. Abbiamo aggiunto un task per rendere il percorso assoluto o fallire subito.

Nel frattempo la suite avanza: dieci sessioni su centocinquanta per la lingua Aleph, con un ritmo di circa diciannove minuti a sessione. A questo passo l'intero braccio non sta in una finestra da quattro ore come pensavamo, ma in circa quattro finestre per ripetizione. Lo abbiamo scritto all'orchestratore: o si accetta il calendario reale, o si ridimensiona la prova.

Fonti: `experiments/results/EXP-005-hard-deepseek-aleph-invalid-relative-aleph-path.jsonl` (33 di 55 round con controllo ok, 0 successi), `experiments/results/EXP-005-hard-deepseek-aleph.jsonl` (10 sessioni, 4 successi, 39 round, 11.190,6 secondi di modello), `inbox/2026-12-09T23-02-T-121.md`.
