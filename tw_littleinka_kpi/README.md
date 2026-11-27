# Little Inka KPI (`tw_littleinka_kpi`)

Vendite di tutte le sedi in un'unica dashboard Odoo 20, pensata prima per il telefono:
pezzi per famiglia (Poké, Sushi, Bevande, Dessert…) divisi tra online e cassa,
fatturato, ordini, scontrino medio, sito/app e sedi. Ogni riquadro apre i dettagli.

In alto il periodo e, a destra del titolo, le sedi: il pulsante apre un elenco con le spunte, per vedere
una sede, alcune o tutte («Tutte le sedi» comprende anche le casse senza sede). Con più sedi a schermo
c'è il confronto «Sedi». Canali e sedi mostrano la loro percentuale sul totale a schermo. Periodo e
sedi restano come li ha lasciati l'utente: nell'indirizzo della pagina e, aprendo la dashboard dal menù,
nella memoria del browser (`localStorage`, chiave `tw_littleinka_kpi.filters`).

Stili: niente `min()`/`max()`/`clamp()` con unità miste negli `.scss`, il compilatore Sass di Odoo li
rifiuta e la grafica di tutto il backend torna a quella vecchia.

## Da dove arrivano i dati

| Vendite | Sorgente | Come |
|---|---|---|
| Online (sito, app) | WooCommerce della sede, child theme Little Inka (`inc/odoo-kpi.php`) | POST `/tw_littleinka_kpi/v1/orders` con `Authorization: Bearer <chiave della sede>`, in coda (Action Scheduler) dopo ogni pagamento, cambio di stato e rimborso |
| Buoni regalo | Carte regalo Odoo (`loyalty.card` / `loyalty.history`) | API `giftcards`: verifica, conversione definitiva, conferma e registro per account online |
| Cassa | Punto vendita di Odoo | le casse (`pos.config`) collegate alla sede, ordini pagati o registrati |

Gli ordini presi al telefono si battono in cassa: non esiste un canale «Telefono». Un ordine inserito a mano in WooCommerce conta come «Sito».

Nessun dato personale dei clienti: il sito invia un codice anonimo (HMAC dell'e-mail), CAP e località.

## Configurazione (Little Inka KPI → Configurazione)

1. **Sedi**: una per sede, con le sue casse. «Crea la chiave per il sito» mostra indirizzo di Odoo
   e chiave una volta sola (in Odoo resta solo l'hash); vanno incollati nel sito della sede in
   WooCommerce → Odoo KPI → «Salva e prova».
2. **Famiglie di prodotti**: Poké, Sushi, Bevande, Dessert e Accessori di partenza, con parole chiave
   modificabili. La famiglia con «Raccoglie il resto» (Accessori) prende le categorie che nessuna parola
   chiave riconosce: niente resta «Da assegnare».
3. **Categorie**: le categorie del sito e della cassa compaiono da sole, già assegnate: con le parole
   chiave, altrimenti con la famiglia della categoria madre della cassa («M» sotto «Crea la tua Poke»),
   altrimenti in Accessori. La famiglia si cambia a mano. «Conta nei pezzi» è spento per le aggiunte
   (categorie con «extra» nel nome): il loro incasso resta nella famiglia, ma una poké con base extra
   è un pezzo solo. Nel dettaglio della famiglia le aggiunte hanno un elenco a parte.
4. **Prodotti con famiglia propria**: un prodotto della cassa che non segue la sua categoria, per
   esempio sacchetti e posate venduti dal tasto «Extras» (creati da soli quando il nome del prodotto
   contiene una parola chiave di un'altra famiglia).
5. Nel sito di ogni sede, «Ordini già fatti → Invia a Odoo» per avere anche lo storico (nessun doppione).

## Modelli

- `tw.littleinka.kpi.sede`, `tw.littleinka.kpi.family`, `tw.littleinka.kpi.category`, `tw.littleinka.kpi.product`
- `tw.littleinka.kpi.order` / `.order.line`: ordini online (upsert per sede + ID WooCommerce)
- `tw.littleinka.kpi.report` / `.report.line`: viste SQL (online + cassa) per pivot, grafici e dashboard
- `tw.littleinka.kpi.dashboard`: dati della client action `tw_littleinka_kpi.dashboard` (`/odoo/littleinka-kpi`)

Gruppi: «Vede la dashboard» e «Amministratore» (sedi, chiavi, famiglie, categorie).

## Test

`odoo -d test_<db> -i tw_littleinka_kpi --test-enable --test-tags /tw_littleinka_kpi --stop-after-init`
(solo su un database di prova: chiave, ricezione ordini, rimborsi, famiglie, dashboard, casse in una sola sede).

## Buoni regalo → punti online (20.0.1.4.0)

Odoo trasferisce il valore del buono dal saldo in cassa all'account online identificato da
`wp:<ID utente WordPress di rete>`. Non conserva nome, email o telefono e non accredita punti
WordPress: quello è compito del sito. Non sono modificati WordPress, app o Cloud Functions.

### Endpoint

Solo POST JSON, con la stessa `Authorization: Bearer <chiave sede>` già usata per `/orders`.
Percorso comune: `/tw_littleinka_kpi/v1/giftcards/`.
La chiave resta sul server del sito, mai nel browser o nel QR. Il sito deve ricavare
`customer_ref` dall’account autenticato, senza fidarsi di un ID scelto dal browser.
Gli importi sono **centesimi interi**, le date di conversione sono UTC (`YYYY-MM-DD HH:MM:SS`).

| Endpoint | Corpo | Esito principale |
|---|---|---|
| `check` | `{code, customer_ref}` | `convertible`, `initial_cents`, `balance_cents`, `convertible_cents`, `expiration_date` |
| `redeem` | `{code, customer_ref, idempotency_key}` | `converted`, `redemption_id`, `amount_cents`, `initial_cents`, `balance_after_cents`, `converted_at`, `state` |
| `confirm` | `{redemption_id, customer_ref}` | `credited`, stesso identificativo e importo; ripetibile |
| `list` | `{customer_ref}` | `listed`, elenco `giftcards` con `masked_code`, valore emesso, importo convertito, saldo attuale `balance_cents`, data e stato |

Risposte: HTTP 200 con `ok` e `status`; autenticazione errata/assente → 401 `unauthorized`;
formato errato → 400 `bad_request`. Esiti di dominio: `invalid`, `linked_other`, `already_mine`,
`exhausted`, `rate_limited`. Un errore imprevisto restituisce `unavailable` senza dettagli interni.
`linked_other` non rivela l'account, l'importo o l'identificativo della conversione altrui.

Il codice è confrontato esattamente, dopo la rimozione di spazi e trattini, mantenendo maiuscole e
minuscole. Il formato verificato nel documento di un buono reale è Code128 con codice grezzo:
non sono interpretati URL o prefissi QR non osservati. Le eventuali collisioni fra codici normalizzati
sono rifiutate. Sono convertibili soltanto buoni regalo attivi, non scaduti, in CHF.

### Flusso del sito e idempotenza

1. Il sito usa `check` e mostra l'importo prima di chiedere la conferma al cliente.
2. Con `redeem` Odoo inserisce un movimento `loyalty.history.used`, con riferimento alla conversione.
   Il saldo Odoo viene calcolato dallo storico: non viene scritto direttamente `card.points`.
3. Il sito accredita i punti **una sola volta per `redemption_id`**, conservando una propria prova
   idempotente dell'accredito. Se cade la rete, ripete `redeem` e riconcilia l'identificativo già noto.
4. Solo dopo l'accredito invia `confirm`, a sua volta idempotente.

Un buono ha una sola conversione, protetta da vincolo UNIQUE e lock della carta. `already_mine`
restituisce importo e data originali anche dopo successive scansioni, anche con una nuova chiave
idempotente. Un altro account riceve soltanto `linked_other`. Le transazioni concorrenti vengono
ritentate da Odoo con una nuova snapshot in caso di conflitto PostgreSQL Repeatable Read.

**Storno:** una conversione `reversed` resta nel registro e non può essere convertita una seconda
volta. Un successivo `redeem` dello stesso account restituisce `already_mine` con `state=reversed`;
`confirm` restituisce `reversed` e `ok=false`. Il sito deve sempre controllare `state` e non accreditare
una conversione annullata. `balance_after_cents` è la fotografia della prima conversione;
`balance_cents` in `list` è invece il saldo corrente disponibile in cassa.

### Impostazioni, registro e storno

In **Little Inka KPI → Configurazione → Buoni regalo**:

- «Converti solo i franchi interi», attivo per default: CHF 32.50 → 3200 centesimi convertiti,
  50 centesimi rimasti in negozio. Se disattivato viene convertito tutto il saldo, al centesimo;
  il futuro client deve gestire questa opzione prima dell'accredito nel plugin dei punti interi.
- Limiti di esiti `invalid` nell'ultima ora: 10 per account e 500 per sede. Sono letti a runtime;
  raggiunta la soglia, non viene cercato il codice. Il contatore account vale su tutte le sedi.

«Buoni regalo online» mostra le conversioni, con ricerca per account, buono, sede, stato e periodo.
«Tentativi buoni regalo» mostra i fallimenti agli amministratori: il codice è mascherato, salvo
le ultime quattro cifre. Nella scheda del buono compare data/account della conversione.

Solo l'**Amministratore del modulo** può usare «Annulla conversione», indicando un motivo.
Lo storno inserisce un movimento `issued` collegato al movimento `used`, riporta il saldo in cassa
e scrive il motivo nel chatter. **I punti WordPress vanno rimossi manualmente in Punti Acquisto**:
la procedura lo avvisa esplicitamente. Nessun accesso API permette storni o modifiche manuali ai saldi.

### Test

`tests/test_giftcard.py`: prima conversione, 100 ripetizioni, altro account, scadenza/disattivazione,
inesistente/esaurito, spesa parziale in cassa, centesimi, impostazioni a runtime, autenticazione e
formato HTTP, limiti, conferma ripetuta, storno e permessi, concorrenza con connessioni reali e due sedi.
Il comando nella sezione Test va eseguito soltanto su un database di prova isolato.
