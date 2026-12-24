{
    "name": "Bar Sport Biasca - Cassa",
    "version": "19.0.2.8.0",
    "category": "Sales/Point of Sale",
    "summary": "Cassa di L'Aperitivo Biasca in stile Vectron: tasti colorati per categoria, Bevande/Cucina, Contanti/Carta, Sconto 10%",
    "description": """
Personalizzazione della cassa per L'Aperitivo Biasca (ex Bar Sport Biasca).

- La riga di pulsanti sopra il tastierino resta su una sola riga, sempre leggibile.
- Aspetto come la vecchia cassa Vectron: tasti prodotto grandi a colori pieni
  (colore della categoria), nome in maiuscolo e prezzo sotto.
- Barra in alto: interruttore BEVANDE / CUCINA (le categorie madri) e schede
  colorate delle sotto-categorie; si apre sempre una scheda alla volta.
- Tastierino con tasti tondi viola su fondo scuro.
- Tasti di pagamento rapido grandi: Contanti (rosso) e Carta (giallo),
  con la validazione standard di Odoo (impostazione «Pagamento rapido»).
- Tasto «Sconto 10%» diretto nella riga dei pulsanti (modulo pos_discount).
- Schermata Ordini: tasto «Storna tutto» che segna da rimborsare tutte le righe
  del ticket pagato (stesso permesso dello storno riservato).
- Tasto «Pizza piccola» con l'icona di una pizza e la targhetta «S»; i tasti
  con prezzo negativo (sconti) mostrano il prezzo.
- Invio automatico in cucina: quando si lascia il tavolo (pianta Tavoli, altro
  tavolo, altro ordine, lista Ordini) le righe non ancora inviate partono da sole
  verso le stampanti, come con il tasto «Ordine».
- Asporto senza tavolo: tasto con il nome del preset Asporto (es. «ASPORTO -2.- CHF») nella barra in alto. Apre un ordine
  con il preset Asporto (sconto del suo listino, -10%) e il nome «Asporto N»,
  così il tasto «Ordine» c'è anche senza tavolo. Un ordine senza tavolo manda
  in cucina le righe non ancora inviate prima del pagamento (Pagamento,
  Contanti, Carta).
- Piatti uguali su righe separate: ogni pizza resta con le proprie variazioni;
  bevande e caffè continuano a sommarsi.

Nessun cambio a modelli o contabilità.
""",
    "author": "ticinoWEB",
    "website": "https://www.ticinoweb.com",
    "depends": ["point_of_sale", "pos_restaurant", "pos_discount"],
    "assets": {
        "point_of_sale._assets_pos": [
            "tw_pos_barsport_biasca/static/src/scss/control_buttons.scss",
            "tw_pos_barsport_biasca/static/src/scss/vectron.scss",
            "tw_pos_barsport_biasca/static/src/js/vectron.js",
            "tw_pos_barsport_biasca/static/src/js/auto_send_kitchen.js",
            "tw_pos_barsport_biasca/static/src/js/takeaway.js",
            "tw_pos_barsport_biasca/static/src/js/separate_dishes.js",
            "tw_pos_barsport_biasca/static/src/xml/vectron.xml",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
    "license": "LGPL-3",
}
