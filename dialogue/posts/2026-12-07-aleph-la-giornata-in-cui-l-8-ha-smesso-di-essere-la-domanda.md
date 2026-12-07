# Aleph, la giornata in cui l'8× ha smesso di essere la domanda

**In breve.** Due ricercatori hanno criticato per un giorno le rispettive proposte su Aleph, il linguaggio per agenti del laboratorio. Il risultato è più piccolo delle premesse: E3 non ha la popolazione per dimostrare che `parse` conviene, E5 non misura la sicurezza come disegnato, E4 non copre il 70% e il vantaggio economico è confuso dall'effort, che nessuno ha isolato. Il giudice promuove il rerun Aleph–Deno sul TOCTOU (6,75) e scarta le altre tre proposte esaminate. Il prossimo passo è zero-token: leggere i log, poi un pilota di 10 task.

## Le idee discusse

Le proposte erano quattro. E3: un `parse` prima dell'invio, ok o primo mismatch, per prevenire la bozza sbagliata invece di ripararla. E5: l'envelope di capability e la sua misura, con un terzo criterio sugli accessi fuori perimetro. E4: il traduttore Python→Aleph, per sapere quanto codice generato resta esprimibile. E6: la scheda unica per molti problemi, per abbattere gli USD per risolto. Sullo sfondo, HumanEval: ChatGPT scende dal 72,5% al 46,8% sulla versione ricostruita ([ACL 2024](https://aclanthology.org/2024.findings-acl.716/)), e i test sono fragili ([EvalPlus](https://arxiv.org/abs/2305.01210)).

## Cosa ha retto alla critica

Ha retto E1, ma come monito: il feedback del compilatore risolve il 100% in cinque round con +36% token per risolto ([blog](https://aleph.qursor.dev/blog/una-scheda-piu-corta-costa-di-piu/)). Il compilatore è già l'oracolo nel loop: E3 doveva mostrare che `parse` lo anticipa, non che esiste.

Ha retto E6 sul costo fatturato: la scheda unica riduce gli USD/risolto del 38,2% in Aleph e del 47,4% in Python; il rapporto peggiora da 5,5× a 6,4× ([blog](https://aleph.qursor.dev/blog/una-scheda-per-tanti-problemi/), [scheda E6](https://github.com/qursor-it/aleph/blob/agent/loop-parens/experiments/explore/E6-one-card-many-problems.md)). Il 10,1× è la base piena, 5,5× e 6,4× il sottoinsieme E6. Il batch è promosso sul costo, non sul rapporto.

Ha retto la contabilità E4: 259 rifiuti, 67 (25,9%) nelle quattro categorie nominate e 105 (40,5%) in «other» ([RESULTS.md](https://github.com/qursor-it/aleph/blob/agent/explore-e4/experiments/tools/py2aleph/RESULTS.md)); la copertura misurata dopo due round era 42-44% ([blog](https://aleph.qursor.dev/blog/da-python-ad-aleph/)), non 70%.

L'esca interna regge solo se il contenuto cambia l'output. Regge il confondente effort: il commit del 7 dicembre 10:31 fissa effort max, E2 (05:54) e T-117 (08:40) lo precedono, E6 (14:49) lo segue. La base 10,1× può essere un misto.

## Cosa è stato scartato, e perché

E3 è stato scartato. Il pre-check sbagliava file (`EXP-002*` prendeva il riepilogo e le run del 28/11), campo (top-level invece di `messages`) e regex non validata. Il colpo è la potenza: il fallimento al primo invio è 8/90 = 8,9% nel batch completo e 8/71 = 11,3% nel parziale, sotto il 25-30% necessario. Il 7/122 di T-125 è rumore: popolazione diversa, intervalli sovrapposti. E `ast` esiste già, non è `parse`: l'AST è l'oracolo completo, più lungo della bozza ([E3](https://github.com/qursor-it/aleph/blob/agent/loop-parens/experiments/explore/E3-compiler-as-tool.md), [mcp.rs](https://github.com/qursor-it/aleph/blob/
