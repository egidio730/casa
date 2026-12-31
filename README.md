# TV Italia

Lista dei canali italiani in chiaro, senza doppioni: prima i nazionali numerati come sulla TV, poi (dal 1001) le TV locali e le radio in ordine alfabetico, dal 2001 i TGR regionali, dal 3001 film, serie, cartoni, documentari, sport e musica.

**[Sfoglia i canali per categoria](CANALI.md)**, con l'esito dell'ultimo controllo.

Indirizzo da inserire in Kodi o VLC:

    https://raw.githubusercontent.com/egidio730/casa/main/tv-italia.m3u

Si aggiorna da sola ogni mattina partendo da [Free-TV/IPTV](https://github.com/Free-TV/IPTV).
Se un canale manca lì, lo cerca in [iptv-org](https://github.com/iptv-org/iptv), ma solo sui server degli editori.
Se non lo trova, tiene l'ultimo indirizzo salvato.
Poi prova ogni indirizzo: se uno non risponde, cerca un'alternativa anche in [canali-tv](https://github.com/MarGraz/canali-tv) e [OpenIPTVItaly](https://github.com/xN1ckuz/OpenIPTVItaly).

- `canali.json`: quali canali ci sono, con numero, nome e gruppo. Si modifica questo per aggiungerne o toglierne.
- `aggiorna.py`: crea la lista.

Contiene solo indirizzi di canali gratuiti, nessun video. Non è un progetto degli editori.

## Cambiare un canale a mano

In `canali.json` aggiungi `"url"` alla riga del canale, per esempio:

    {"numero": 7, "nome": "La7", ..., "url": "https://indirizzo-nuovo/playlist.m3u8"}

Quell'indirizzo ha la precedenza e non viene sovrascritto. Togli `"url"` per tornare all'aggiornamento automatico.

## Nascondere un canale

Aggiungi `"nascosto": true` alla riga del canale in `canali.json`.
