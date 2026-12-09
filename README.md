# odoo-migration-temp-third-party-modules

Su questa repo privata mettiamo tutti i moduli che migriamo durante le migrazioni che sono originariamente moduli di terze parti come OCA o altri sviluppatori, e li migriamo temporaneamente fino a quando non escono versioni ufficiali dello stesso modulo.

Una volta che il modulo ufficiale da parte degli sviluppatori di terze parti viene rilasciato, si dovrà eliminare il modulo da questa repo transitoria e installare sull'Odoo dove stiamo lavorando il modulo ufficiale.

Un ramo per versione di Odoo (`19.0`, `20.0`, …).

Qui stanno anche i moduli **nostri** (`tw_*`) che **non sono adatti alla vendita al pubblico**: moduli fatti per un
solo cliente, aiuti di migrazione, moduli che funzionano solo insieme a un'altra personalizzazione. Il repo
`extra-addons-tw` è letto dall'Odoo Apps Store, che mette in vendita ogni modulo che trova: lì vanno solo i moduli
vendibili. Questo repo è privato e lo store non lo legge.

## Moduli ticinoWEB non in vendita — ramo 19.0

| Modulo | Cliente | Perché non è in vendita |
| --- | --- | --- |
| `tw_pos_barsport_biasca` | Bar Sport Biasca (L'Aperitivo), server `BarSportBiasca-ODOO`, database `LAperitivo`, cartella `/mnt/extra-addons` | Stile della cassa fatto per un solo cliente: i pulsanti sopra il tastierino restano su una riga e il testo si rimpicciolisce per farli stare tutti |
