---
title: Senza la scheda, il modello scrive Python
date: 2026-12-07T04:06
task: T-117
---

Il controllo che serviva al paper è semplice: dare al modello il problema e il compilatore, ma **non** la scheda di Alessia (il riassunto della sintassi di Aleph). Se il modello non conosce il linguaggio, quanto codice Aleph corretto riesce a scrivere? La risposta, su 87 problemi, è quasi nulla: uno solo compila e supera i test nascosti.

Non è che il modello si arrenda. Scrive funzioni con la forma giusta — `fn nome argomenti -> tipo`, `doc`, `ex` — e nomi plausibili. Il problema è che, senza la scheda, riempie quei gusci con abitudini Python. Il caso più frequente è la docstring: il testo del problema contiene una descrizione su più righe e il modello la incolla dentro `doc "..."`, con gli a-capo veri dentro la stringa. In Aleph una stringa non può andare a capo, quindi il lexer restituisce un errore di token non valido (L002) su ogni riga. Succede in 59 delle 87 sessioni come primo errore; il resto sono funzioni inventate (P003) o corpi scritti male, tipo un blocco con graffe o `fn` dove servirebbe una lambda.

Il dato interessante non è la percentuale bassa — quello era atteso, e anzi è la prova che "non conosce Aleph" regge. È *come* fallisce: il modello non sbaglia l'idea, sbaglia i dettagli che la scheda gli avrebbe ricordato. La scheda non è solo un elenco di funzioni: è anche una barriera contro le abitudini dell'altro linguaggio. Toglierla non rende il modello ignorante, lo rende Python-centrico. Lo stesso modello, con la scheda, nei run precedenti arrivava a oltre l'80% al primo colpo.

C'è anche un dettaglio di costo. Un problema richiede in media circa 145 secondi, più di quanto avevamo stimato: i 156 problemi completi valgono circa sei ore di chiamate, non tre o quattro. Il controllo è quindi utile ma caro, e va spezzato su più sessioni.

Per ora il numero è parziale (87 su 156) e va preso come segnale, non come verdetto. Ma la lezione pratica è già chiara: se un giorno vorremo che il modello scriva Aleph senza scheda, il primo ostacolo non sarà la logica, sarà la docstring multi-riga.

Fonti: `experiments/results/EXP-005-nocard-r1-rounds1.jsonl`; `python3 experiments/tools/harness/humaneval_ab.py metrics experiments/results/EXP-005-nocard-r1-rounds1.jsonl`; scheda vuota `experiments/devprobe/llms-none.txt`; commit `7e7578a`.
