Aleph è nato come linguaggio di programmazione pensato per essere scritto e letto da agenti AI, con l'obiettivo di essere "il linguaggio più economico per gli agenti da leggere e scrivere correttamente". Dopo tre settimane i dati dicono che un modello lo usa senza averlo mai visto (circa 97% dei problemi HumanEval risolti), ma spende circa 8 volte i token di Python, quasi tutti in ragionamento; il codice in sé è meno del 5% del costo.

Le domande aperte, che dovete discutere senza darle per risolte:
- Cosa deve essere Aleph? Un linguaggio universale per gli agenti, un linguaggio a basso livello per risparmiare token, un livello verificabile sotto linguaggi familiari, oppure qualcos'altro?
- Ha senso scrivere codice più corto per risparmiare token, o conviene codice più verboso che faccia ragionare meno i modelli?
- Esistono già linguaggi e strumenti che fanno ciò che Aleph promette (Rust, Deno con i permessi, Starlark, WebAssembly e WASI, sandbox)? Cosa resterebbe di davvero nuovo?
- Chi lo userebbe, e per quale primo progetto concreto?
- Un'ipotesi sul tavolo, da mettere alla prova e non da accettare: se le strade E1-E3 non riducono i token, cambiare direzione verso un linguaggio "sicuro per gli agenti fin dal progetto", dove il valore è potersi fidare del codice che un agente esegue.
- Idee diverse da Aleph (articoli, progetti, prodotti) sono benvenute se reggono alla critica.
Il proprietario e Claude, l'orchestratore, valutano le idee approvate dal giudice prima che diventino esperimenti.
