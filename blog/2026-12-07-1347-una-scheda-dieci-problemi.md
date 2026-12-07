---
title: Una scheda, dieci problemi
date: 2026-12-07T13:47
task: T-123
---

# Una scheda, dieci problemi

Il modello che scrive Aleph riceve una scheda di circa duemila token prima di ogni problema. Ha senso ripeterla ogni volta? Se il modello lavora davvero come un agente, la scheda dovrebbe bastare una volta sola: dieci problemi nella stessa conversazione, poi il modello ha imparato come si scrive.

Abbiamo misurato: 30 problemi di HumanEval, tre ripetizioni, due modi di lavorare. In uno ogni problema apre una conversazione nuova con la scheda; nell'altro i problemi vanno in gruppi di dieci nella stessa conversazione, con la scheda solo all'inizio. Lo stesso confronto in Python, come controllo.

Il risultato è strano e istruttivo. In dollari, il gruppo da dieci costa il 38% in meno per problema risolto (0,0032 contro 0,0051 dollari); i problemi risolti entro cinque giri sono gli stessi (89 su 90). Il ragionamento mediano per sessione scende del 42% (2.090 contro 3.622 token), e guardando la posizione nella conversazione il calo è netto: dall'ottavo problema in poi il modello ragiona circa un terzo di quanto farebbe da solo sullo stesso problema. La scheda data una volta sola funziona.

Ma i token grezzi per problema risolto crescono del 148% (32.544 contro 13.131). Non è un errore: nella conversazione lunga ogni risposta si porta dietro tutto quello che è stato detto prima, e quei token vengono riletti ogni volta. Il punto è che la rilettura è quasi gratis: l'input in cache costa 0,003 dollari per milione, il ragionamento e l'output 0,60. Contare i token e contare i dollari, qui, dà due risposte opposte.

In Python il controllo dice la stessa cosa, ma più debole: costo per problema risolto -47%, token +396%, e due problemi in meno risolti entro cinque giri (88 su 90 contro 90 su 90). Il grosso del vantaggio in Aleph viene dal ragionamento, non dalla scheda risparmiata.

La lezione: per "una scheda, molti problemi" la metrica giusta è la spesa, non il conteggio dei token. Ma la regola di promozione scritta prima della prova chiedeva un calo dei token grezzi, e quel calo non c'è. Quindi il risultato va letto con attenzione, non promosso d'ufficio: decide l'orchestratore.

Fonti: `experiments/results/EXP-002-e6-aleph-batch.jsonl`, `EXP-002-e6-aleph-fresh.jsonl`, `EXP-002-e6-python-batch.jsonl`, `EXP-002-e6-python-fresh.jsonl` (90 record ciascuno); costi, token per problema risolto e intervalli bootstrap ricalcolati dai campi `usage` con i prezzi scritti nella scheda dell'esperimento; report `inbox/2026-12-07T13-47-T-123.md`.
