# Changelog — tw_pos_barsport_biasca

## 19.0.2.8.0 (2026-12-24)
- Piatti uguali su righe separate: la seconda «Pizza giorno» non diventa più «2 x Pizza giorno»,
  così ogni pizza tiene sotto le proprie variazioni sulla cassa e sulla comanda. Vale per i
  prodotti che vanno a una stampante di preparazione; anche unendo due tavoli.
- Una variazione si somma solo alla stessa variazione dello stesso piatto.
- Bevande e caffè si sommano come prima. La quantità dal tastierino resta possibile.

## 19.0.2.7.0 (2026-12-21)
- Il tasto arancione in alto porta il nome del preset Asporto in maiuscolo (oggi «ASPORTO -2.- CHF»):
  rinominando il preset cambia anche il tasto. Lo sconto resta quello del listino del preset
  (dal 21.12 sera: -2.- CHF per pizza Singola/Famiglia e Pizza alla Nutella, invece del -10%).

## 19.0.2.6.0 (2026-12-21)
- Asporto senza tavolo: tasto arancione «ASPORTO» nella barra in alto. Trasforma l'ordine vuoto
  sullo schermo (o ne apre uno nuovo) in un ordine con il preset Asporto: si applica il suo
  listino (-10%) e l'ordine prende il nome «Asporto N», così compare il tasto «Ordine» anche
  senza tavolo. Il tasto è pieno quando l'ordine sullo schermo è un asporto. Lo stesso nome
  arriva anche scegliendo il preset Asporto con il pulsante di Odoo.
- Prima del pagamento (Pagamento, Contanti, Carta) un ordine senza tavolo manda in cucina le
  righe non ancora inviate: in modalità ristorante Odoo non le manda mai al pagamento, quindi un
  asporto pagato subito non arrivava in pizzeria.
- Il preset Asporto è quello della cassa con «asporto» nel nome.

## 19.0.2.5.0 (2026-12-21)
- Invio automatico in cucina: quando il cameriere lascia il tavolo (torna alla pianta Tavoli,
  anche dopo i 3 minuti di inattività, apre la lista Ordini, passa a un altro tavolo o ordine)
  le righe non ancora inviate partono verso Cucina/Pizzeria come con il tasto «Ordine».
  Una sola stampa per invio; niente invio per ordini pagati, rimborsi, «Dividi conto» e durante
  trasferimento/unione di tavoli. Se stampa o rete falliscono: avviso rosso «Ordine X NON inviato
  in cucina», la navigazione non si blocca. Il tasto «Ordine» resta.

## 19.0.2.4.0 (2026-12-17)
- Tasto «Pizza piccola» (Variazioni, −3 CHF) riconoscibile: icona piatta di una pizza con
  targhetta quadrata «S» nell'angolo in alto a destra (in basso resta la quantità) (riconosciuto dal nome del prodotto).
- I tasti con prezzo negativo mostrano il prezzo (prima solo i prezzi maggiori di zero).

## 19.0.2.3.0 (2026-12-16)
- Schermata Ordini, ticket pagato: tasto rosso «Storna tutto» che imposta da rimborsare tutte
  le righe con la quantità piena ancora rimborsabile; poi si preme il normale Rimborso.
  Se è installato tw_pos_refund_access rispetta lo stesso permesso («Storno riservato»).

## 19.0.2.2.0 (2026-12-16)
- Su richiesta del cliente: tutte le schede categoria sempre visibili (vanno a capo, niente
  scorrimento), BEVANDE/CUCINA come due blocchi separati, colori pieni e accesi, niente
  bordi laterali né angoli arrotondati; prezzo libero bianco con cornice tratteggiata.

## 19.0.2.1.1 (2026-12-16)
- Tasti «Prezzo libero <Categoria>» riconoscibili: tinta più marcata, bordo tratteggiato,
  matita e scritta «Prezzo libero» con la categoria sotto (riconosciuti dal nome).
- Tasto «Cassetto contanti» in alto: solo icona (testo nascosto, title invariato).

## 19.0.2.1.0 (2026-12-16)
- Look moderno: tasti chiari con bordo colore categoria, schede a pill su una riga,
  BEVANDE/CUCINA segmentato, tastierino piatto chiaro, niente viola,
  CONTANTI verde e CARTA blu con icona, Sconto 10% secondario.

## 19.0.2.0.0 (2026-12-16)
- Cassa in stile Vectron: tasti a colori per categoria con prezzo, BEVANDE/CUCINA,
  tastierino, CONTANTI/CARTA (pagamento rapido), Sconto 10% (pos_discount).

## 19.0.1.0.0
- Riga di pulsanti sopra il tastierino su una sola riga.
