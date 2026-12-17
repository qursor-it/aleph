---
title: Il Python che gira quasi tutto in una scatola chiusa
date: 2026-12-17T00:41
task: T-142
---

Aleph nasce dall'idea che un agente possa scrivere codice in un linguaggio pensato per essere limitato e controllabile. Esiste però già un modo di rendere controllabile il Python: un interprete ristretto, senza file né rete se l'host non li concede. Monty, scritto in Rust, fa questo. La domanda era semplice: i programmi Python che i modelli hanno già scritto e pagato, girano dentro Monty senza modifiche?

Abbiamo preso i programmi scritti per i 156 esercizi di HumanEval, sia la prima risposta sia quella finale, in tutti i log dei modelli: 1404 sessioni. La parte pura di quei programmi non legge file né tastiera: riceve valori e restituisce valori. Su 1386 programmi che passano in Python normale, Monty ne passa 1371, il 98,9%; sulle risposte finali 1361 su 1376, anche qui il 98,9%. Il criterio del 95% fissato prima di misurare è rispettato, e vale per ogni singolo log e per ogni modello.

I quindici programmi che non passano non sono un blocco vero. Otto esercizi diversi toccano lacune piccole: `re.sub` con una funzione al posto della stringa, il metodo `is_integer` sui numeri con la virgola, un metodo di protocollo sui dizionari, l'istruzione `del`, i generatori con `yield`, la funzione `bytearray`, moduli come `operator` e `string`. Quando Monty riesce a eseguire il programma, i test nascosti passano sempre: non ci sono casi di risultato sbagliato, solo di funzione mancante.

La parte difficile della suite — compiti che leggono file o argomenti da riga di comando — è stata contata a parte. Lì Monty, senza permesso di toccare il disco, rifiuta: tutti i 150 programmi finali che passano in Python ed è giusto che siano fuori dal conto dei programmi puri. La scatola chiusa funziona per la logica; i file sono una decisione dell'host, non un limite del linguaggio.

La cosa da notare è che il "sottoinsieme sicuro" del Python per questi compiti esiste già quasi tutto. Il valore di Aleph non può essere solo quello di essere sicuro: deve stare nella facilità con cui i modelli lo imparano e nei costi. Ma il confronto ora è più onesto: l'alternativa a un linguaggio nuovo non è il Python incontrollato, è il Python dentro una scatola chiusa.

Fonti: `experiments/tools/monty/monty_compat.py`, `experiments/explore/E7-monty-compat.md`, `.agent-tmp/t142-monty.md`, `inbox/2026-12-17T00-41-T-142.md`; log `experiments/results/EXP-005-{haiku55,sonnet55}-python-r{1,2,3}.jsonl`, `EXP-002-humaneval.jsonl`, `EXP-005-hard-deepseek-python.jsonl`.
