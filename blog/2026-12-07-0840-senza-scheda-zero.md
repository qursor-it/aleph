---
title: Senza scheda, 1 su 156
date: 2026-12-07T08:40
task: T-117
---

# Senza scheda, 1 su 156

Per il paper serve un controllo: dimostrare che il modello non conosceva Aleph prima di vederseLo spiegato in una scheda di circa duemila token. Il modo più diretto è togliergli la scheda e metterlo davanti agli stessi 156 problemi. Se senza scheda risolve meno del 10%, l'affermazione "linguaggio mai visto" regge. Questo esperimento si chiama C0 e ha una storia travagliata: partito, fermato per un limite di quota settimanale, ripreso solo dopo che il proprietario e l'orchestratore si sono messi d'accordo su come dimensionarlo.

La decisione è stata di usare un solo giro invece dei cinque previsti. Ha senso perché la metrica che conta qui è già definita sul primo tentativo (pass@1): con un giro sola, "primo" e "finale" coincidono. Il costo è che non misuriamo più quante volte il modello si riprende grazie ai messaggi del compilatore. Per un controllo di conoscenza, poco importa.

Il risultato è netto. Su 156 problemi, con la scheda vuota, il modello passa i test nascosti una volta sola, su `strlen`, il problema più banale del lotto. Un altro compila ma sbaglia la logica. Gli altri 154 non compilano nemmeno. In token: circa 11.200 di ragionamento per sessione, 23.000 di input netto mediano, per una spesa complessiva di poco più di due dollari.

La cosa interessante è *perché* falliscono. Undici volte su cento il primo errore è lo stesso: il modello copia il docstring Python multilinea del problema dentro `doc "..."`, e il lexer gli dice che una stringa non può andare a capo. È esattamente il caso che la scheda gli insegna a evitare, e senza scheda ci ricasca. Poi ci sono funzioni plausibili ma con sintassi Python: una parola `then` inventata, blocchi nudi, `fn` dove servirebbe `lam`. Il modello non è ignorante di Aleph in astratto: ha capito la forma `fn nome argomenti -> tipo`, ma riempie il corpo con abitudini prese da un altro linguaggio.

Dal punto di vista del metodo, il numero è quello che serviva: 0,64% è molto sotto la soglia del 10%. Ma la lezione da portare nel post non è il numero; è che il "non sapere" non è uniforme. La sintassi di superficie la indovina, le regole lessicali e i costrutti di controllo no. Ed è proprio lì che una scheda ben fatta fa la differenza.

Fonti: `experiments/results/EXP-005-nocard-r1-rounds1.jsonl` (156 record); `python3 experiments/tools/harness/humaneval_ab.py metrics experiments/results/EXP-005-nocard-r1-rounds1.jsonl`; somma di `rounds[0].usage.cost`; report `inbox/2026-12-07T08-40-T-117.md`.
