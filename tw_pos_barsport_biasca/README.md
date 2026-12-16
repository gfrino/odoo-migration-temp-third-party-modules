# tw_pos_barsport_biasca — cassa L'Aperitivo Biasca (Odoo 19)

Personalizzazione della cassa (POS) di L'Aperitivo Biasca, ex Bar Sport Biasca.
Server `BarSportBiasca-ODOO`, DB `LAperitivo`, servizio `odoo-laperitivo`.

## 19.0.2.1.0 — stile moderno
- Stesse funzioni, aspetto da app tablet: fondo grigio chiarissimo, nessun viola.
- Tasti prodotto chiari (tinta tenue della categoria) con bordo sinistro nel colore
  della categoria, angoli 12px, ombra morbida, testo normale, prezzo in una piccola pill;
  altezza ~84px, colonne che si adattano alla larghezza (niente piastrelle giganti).
- BEVANDE / CUCINA come controllo segmentato a sinistra; schede a pill su una riga
  scorrevole, colore pieno solo sulla scheda aperta.
- Tastierino con tasti piatti bianchi e bordo sottile; modo selezionato in ardesia scura.
- Pagamento/Invia in un solo colore primario sobrio (ardesia), Configura tavolo/scheda neutri.
- CONTANTI verde e CARTA blu, con icona; Sconto 10% come pulsante secondario a pill.

## 19.0.2.0.0 — stile Vectron
- Tasti prodotto a colori pieni: colore = campo *Colore* della prima categoria POS del prodotto,
  nome in maiuscolo, prezzo sotto (i «Prezzo libero» a 0 CHF senza prezzo).
- Barra in alto: BEVANDE / CUCINA = categorie madri (id 23 / 24); a destra le schede colorate
  delle sotto-categorie. Toccando BEVANDE o CUCINA si apre la prima scheda del gruppo.
- Palette (indice colore → colore): 0 grigio, 1 bordeaux, 2 giallo, 3 turchese, 4 blu notte,
  5 viola, 6 rosa, 7 nero, 8 verde, 9 arancio, 10 rosso, 11 azzurro. Si cambia dal backend
  (POS → Configurazione → Categorie), poi ☰ → Ricarica dati sulla cassa.
- Tastierino con tasti tondi viola su fondo scuro.
- Pagamento rapido (impostazione standard «Fast Payment Validation» con Contanti e Carta):
  CONTANTI rosso, CARTA giallo.
- Tasto «Sconto 10%» nella riga sopra il tastierino (pos_discount, percentuale = *discount_pc*
  della cassa).

## 19.0.1.0.0
- Riga di pulsanti sopra il tastierino su una sola riga, testo che si adatta alla larghezza.
