{
    "name": "Bar Sport Biasca - Cassa",
    "version": "19.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Pulsanti sopra il tastierino della cassa su una riga, tutti leggibili",
    "description": """
Personalizzazione della cassa per Bar Sport Biasca (L'Aperitivo).

La riga di pulsanti sopra il tastierino (Cliente, Nota, tipo di consumazione,
Portata, salva, altre azioni) resta su una sola riga: il testo si rimpicciolisce
in base alla larghezza del pannello, così nessun pulsante viene tagliato.
""",
    "author": "ticinoWEB",
    "website": "https://www.ticinoweb.com",
    "depends": ["point_of_sale", "pos_restaurant"],
    "assets": {
        "point_of_sale._assets_pos": [
            "tw_pos_barsport_biasca/static/src/scss/control_buttons.scss",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
    "license": "LGPL-3",
}
