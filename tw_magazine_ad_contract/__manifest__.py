{
    "name": "Contratto pubblicità riviste",
    "summary": "Il modulo cartaceo «Contratto pubblicità riviste» in Odoo: formato, uscite per rivista, prezzo automatico e preventivo con una riga per uscita",
    "description": """
Contratto pubblicità riviste
============================

Riproduce il modulo cartaceo dell'editore: dati del cliente, griglia dei formati con i prezzi
per 1, 3, 6 e 11 uscite, uscite da spuntare per ogni rivista, bozza, link per il banner,
importo totale e scontato, pagamento e note. Il prezzo segue da solo il formato e il numero
di uscite della rivista. «Crea il preventivo» genera un preventivo di vendita con una riga
per ogni uscita (sezione per rivista) e l'eventuale sconto concordato su una riga a parte.

Riviste, uscite, formati e listino si cambiano da Vendite → Configurazione → Pubblicità riviste.

Version History
---------------
* 20.0.1.0.0: prima versione (modulo a schermo, contratti, listino, preventivo per uscita).
""",
    "version": "20.0.1.0.0",
    "category": "Sales/Sales",
    "author": "ticinoWEB",
    "website": "https://www.ticinoweb.com",
    "license": "LGPL-3",
    "depends": ["sale_management"],
    "data": [
        "security/ir.access.csv",
        "data/product_data.xml",
        "data/sequence_data.xml",
        "data/magazine_data.xml",
        "data/format_data.xml",
        "views/ad_config_views.xml",
        "views/ad_contract_views.xml",
        "views/sale_order_views.xml",
        "views/res_company_views.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "tw_magazine_ad_contract/static/src/contract_form/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
