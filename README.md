# TV Italia

Lista dei canali nazionali in chiaro, numerati come sulla TV e senza doppioni.

Indirizzo da inserire in Kodi o VLC:

    https://raw.githubusercontent.com/egidio730/casa/main/tv-italia.m3u

Si aggiorna da sola ogni mattina partendo da [Free-TV/IPTV](https://github.com/Free-TV/IPTV).
Se un canale manca lì, lo cerca in [iptv-org](https://github.com/iptv-org/iptv), ma solo sui server degli editori.
Se non lo trova, tiene l'ultimo indirizzo salvato.

- `canali.json`: quali canali ci sono, con numero, nome e gruppo. Si modifica questo per aggiungerne o toglierne.
- `aggiorna.py`: crea la lista.

Contiene solo indirizzi di canali gratuiti, nessun video. Non è un progetto degli editori.
