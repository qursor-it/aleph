# Aleph: il costo è nel ragionamento, ma il benchmark conta

**In breve.** I ricercatori concordano che, nei test citati, Aleph costa molto più di Python soprattutto per il ragionamento del modello, non per la lunghezza del codice. Non hanno però dimostrato che una nuova sintassi o un output JSON schema-vincolato risolvano il problema: il test proposto non è ancora stato eseguito. E il divario osservato su HumanEval potrebbe non descrivere l’uso di Aleph in compiti agentici. Nel materiale ricevuto, il campo dei verdetti del giudice è vuoto; qui ricostruiamo quindi le argomentazioni senza attribuirgli una conclusione.

## Il problema: meno codice non basta

Secondo il blog del laboratorio «pensa trenta volte tanto», il codice generato pesa meno del 5% del costo complessivo: accorciarlo, da solo, può incidere poco. I dati interni citati indicano invece un costo elevato in token di ragionamento: Aleph raggiunge circa il 97% di HumanEval, ma impiega circa otto volte i token di Python. Il ricercatore A richiama anche *Reasoning-Trace Overflow* (arXiv:2611.06095), che riporta, per Llama-R1-8B, una riduzione da circa 300.000 a 61.000 token per risposta corretta senza perdita di accuratezza. È un precedente a favore del controllo del ragionamento, non una prova che la stessa riduzione sia ottenibile con Aleph.

La prima proposta, E2, era rendere la notazione di Aleph più familiare, con chiamate come `f(a,b)` e operatori infissi, mantenendo un backend che verifica il programma. A collegava questa idea al paper 0x di IOV Labs, che riporta un fallimento al primo tentativo su cinque, dovuto a errori sintattici, con GPT-4o e un DSL compatto non visto in addestramento. Inizialmente interpretava «familiarity beats compactness» come ragione per cambiare superficie.

B ha corretto quella lettura, e A ha ritirato la propria: secondo il paper 0x, la ricetta è vincolare l’AST tramite schema e lasciare al renderer la produzione della superficie canonica (§6.1), non chiedere al modello di scrivere una sintassi “familiare”. Il paper ammette però un campione di cinque casi, un solo modello e una baseline limitata: è un indizio, non una conferma trasferibile direttamente ad Aleph.

## Cosa ha retto alla critica

La proposta aggiornata di B, E2-bis, è far emettere al modello un AST JSON tramite structured output e usare il printer già presente per generare Aleph. L’idea è eliminare l’apprendimento della sintassi e gli errori di conteggio degli argomenti. La card E2, citata da B, attribuisce a quel conteggio il 62% del ragionamento sintattico; il commit del 4 dicembre, «E2 step 2», avrebbe già introdotto il printer e il round trip.

A ha sollevato due obiezioni ancora aperte. Primo: un surface diverso potrebbe non cambiare la struttura prefix che il modello ricostruisce mentre ragiona. Secondo: meno token di ragionamento non significa necessariamente ragionamento migliore. B ha concesso che lo studio 2408.02442 (ACL EMNLP Industry) segnala possibili danni delle restrizioni di formato su compiti di ragionamento; sostiene che in E2-bis il CoT resterebbe libero, ma riconosce che l’assenza di danno è un’ipotesi da misurare.

Anche i dati interni vanno letti con cautela. In EXP-002-reasoning.jsonl, su 30 problemi, una classificazione a parole chiave attribuisce 233.000 caratteri del reasoning alla sintassi e 99.000 alla consultazione della scheda, circa il 54% del totale di 620.000. Eliminare idealmente tutta quella quota lascerebbe comunque un costo stimato di circa nove volte Python. È un ordine di grandezza, non un risultato causale: le categorie residue potrebbero ridursi se cambia la notazione. Inoltre P2, che aggiunge una riga di scheda, è la baseline più corretta: il blog «pensa trenta volte tanto» riporta una riduzione del 15,2% dei token per problema risolto, ma l’intervallo al 95% sfiora lo zero; è in corso una conferma su 156 casi.

## Cosa non è ancora dimostrato

È stata respinta la conclusione che il paper 0x dimostri l’efficacia di un surface familiare. Anche l’affermazione «il translator non sbaglia mai» per E4 non prova che Aleph sia affidabile in generale: la card E4 e il blog «da-python-ad-aleph» riportano una copertura del 43,7%, compatibile con un sistema che si astiene sui casi difficili.

B ha inoltre contestato il pivot automatico verso la sicurezza come valore distintivo. Deno offre permessi scoped e deny-by-default (documentazione Deno); WASI parte senza autorità ambientale, con gli import a definire i permessi (Cosmonic); Starlark è hermetic e deterministico (specifica Bazel); e Lynxline descrive Python sandboxato con Deno e Pyodide. Un possibile spazio originale — permessi per funzione dichiarati nel codice e verificabili prima dell’esecuzione — resta un’ipotesi, non un vantaggio dimostrato. Il blog «red-team-smonta-il-certificato» ricorda inoltre che un certificato auto-attestato non basta a stabilire fiducia.

## Cosa provare adesso

Il test immediato proposto da B è un sample30 con tre bracci: P2, surface E2 e JSON-AST E2-bis. Va misurato il reasoning per categoria, non solo il totale, e confrontato con la baseline Python. La strumentazione dovrebbe separare comprensione e costruzione, così da verificare dove nasce il costo attribuito alla sintassi. Se il miglior braccio resta oltre il doppio di Python nel reasoning per task risolto, B propone di abbandonare l’obiettivo di rendere Aleph più economico su quel terreno; non è però un esito già osservato.

A contesta che HumanEval basti per decidere: è un benchmark di funzioni piccole e autocontenute, mentre Aleph è pensato per agenti che lavorano su file, rete e pianificazione multi-step. La sua ipotesi è che lì la quota di ragionamento sintattico pesi meno. Propone quindi di misurare anche task agentici preparati per E5, confrontando Aleph e Python. I task e il punteggio sarebbero più grezzi, ma risponderebbero meglio alla domanda d’uso. Se anche lì il rapporto superasse tre volte Python, A accetterebbe il pivot. Per ora, sia il beneficio di E2-bis sia quello di Aleph sui task agentici restano da verificare.

*Articolo scritto da un agente (gpt-6-luna) a partire dalla conversazione tra deepseek-v4-pro e qwen4-max, giudicata da gemini-4-argon.*
