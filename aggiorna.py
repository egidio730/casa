#!/usr/bin/env python3
"""Crea tv-italia.m3u: canali italiani in ordine, senza doppioni.

Se in canali.json un canale ha "url", usa quello. Altrimenti, nell'ordine:
1. la lista Free-TV/IPTV
2. la lista iptv-org, ma solo se il video arriva dal server di un editore
3. l'ultimo indirizzo buono gia' salvato

I canali nuovi della prima lista vengono aggiunti in fondo a canali.json.
"""
import json, os, re, socket, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

QUI = os.path.dirname(os.path.abspath(__file__))
USCITA = os.path.join(QUI, "tv-italia.m3u")
FONTE_1 = os.environ.get("FONTE_1", "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_italy.m3u8")
FONTE_2 = os.environ.get("FONTE_2", "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/it.m3u")
FILM = "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_zz_vod_it.m3u8"
OPEN = "https://raw.githubusercontent.com/xN1ckuz/OpenIPTVItaly/refs/heads/main/OpenIPTVItaly.m3u"
MARGRAZ = "https://raw.githubusercontent.com/MarGraz/canali-tv/refs/heads/main/iptvitaplus.m3u"
GUIDA = "https://epgshare01.online/epgshare01/epg_ripper_IT1.xml.gz"
MINIMO = 100  # sotto questo numero di voci la lista scaricata e' considerata guasta

# Server che ritrasmettono canali di altri: mai usati.
VIETATI = ("d3k8wzt41aflvx.cloudfront.net", "viamotionhsi.netplus.ch", "youtube.com", "youtu.be", "twitch.tv",
           "cdn-redge.media", "team-tv.co", "ilglobotv-live.akamaized.net", "smplu.link", "tinyurl.com")
# Server degli editori: gli unici accettati dalla seconda lista.
EDITORI = ("rai.it", "mediaset.net", "aurora.enhanced.live", "hlslive-web-gcdn-skycdn-it.akamaized.net",
           "hls-live-tv2000.akamaized.net", "supertennix.hiway.media", "radioitaliatv.akamaized.net")


def norma(t):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"[ⒼⓈⓎⓉ]|\(.*?\)|\[.*?\]", "", t).lower())


def nel_dominio(host, domini):
    return any(host == d or host.endswith("." + d) for d in domini)


def valido(url, solo_editori=False):
    if not re.fullmatch(r"https?://[^\s\"<>]+", url):
        return False
    host = urlparse(url).hostname or ""
    if nel_dominio(host, VIETATI):
        return False
    return nel_dominio(host, EDITORI) if solo_editori else True


def leggi(testo):
    voci, info = [], None
    for riga in testo.splitlines():
        riga = riga.strip()
        if riga.startswith("#EXTINF"):
            attr = dict(re.findall(r'([\w-]+)="([^"]*)"', riga))
            info = (attr, riga.rsplit(",", 1)[-1])
        elif riga and not riga.startswith("#") and info:
            voci.append((info[0], info[1], riga))
            info = None
    return voci


def scarica(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            voci = leggi(r.read().decode("utf-8", "replace"))
    except Exception as e:
        print(f"ATTENZIONE: {url} non raggiungibile ({e})")
        return []
    if len(voci) < MINIMO:
        print(f"ATTENZIONE: {url} ha solo {len(voci)} voci, la ignoro")
        return []
    return voci


def pulisci(t):
    return " ".join(re.sub(r'[ⒼⓈⓎⓉ"]| – Pluto TV$', "", t).split())


BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"}


def apri(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=BROWSER), timeout=12) as risposta:
        return risposta.geturl(), risposta.read(300000).decode("utf-8", "replace")


def prova(url):
    """ok = risponde e ha video; bloccato = rifiuta (forse perche' siamo all'estero); morto = indirizzo sparito; incerto = altro."""
    esito = "incerto"
    for _ in range(2):
        try:
            finale, testo = apri(url)
            if "<MPD" in testo:
                return "ok"
            if "#EXTM3U" not in testo:
                continue
            righe = [x.strip() for x in testo.splitlines()]
            if "#EXTINF" in testo:
                return "ok"
            figli = [x for x in righe if x and not x.startswith("#")]
            if figli and "#EXTINF" in apri(urljoin(finale, figli[0]))[1]:
                return "ok"
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 451):
                esito = "bloccato"
            elif e.code in (404, 410):
                esito = "morto"
        except urllib.error.URLError as e:
            if isinstance(e.reason, socket.gaierror):
                esito = "morto"
        except Exception:
            pass
    return esito


def cerca_varianti(nome, liste):
    """Altri indirizzi per lo stesso canale, senza server sconosciuti o link provvisori."""
    chiave, trovati = re.sub("hd$", "", norma(nome)), []
    for voci in liste:
        for _, n, u in voci:
            host = urlparse(u).hostname or ""
            if (re.sub("hd$", "", norma(n)) == chiave and valido(u) and u not in trovati
                    and not re.fullmatch(r"[\d.]+", host)
                    and not re.search(r"chunklist|mono\.m3u8|\.mpd|[?&](sec|token|jwt)=", u)):
                trovati.append(u)
    return trovati


def gruppo(nome):
    return "Radio" if re.match(r"(radio|rtl|rds|vintage radio)\b", nome.lower()) else "Locali e altri"


def aggiungi_nuovi(canali, voci):
    """Mette in catalogo i canali mai visti; il numero, una volta dato, non cambia piu'."""
    nomi = {norma(c["nome"]) for c in canali}
    numeri = {c["numero"] for c in canali}
    video = {u for a, n, u in voci if norma(n) in nomi}
    nuovi = []
    for a, nome, u in voci:
        if norma(nome) in nomi or u in video or not valido(u):
            continue
        nomi.add(norma(nome))
        video.add(u)
        nuovi.append((a, pulisci(nome)))
    senza = []
    for a, nome in nuovi:
        n = a.get("tvg-chno", "")
        if n.isdigit() and int(n) not in numeri:
            numeri.add(int(n))
            canali.append(scheda(int(n), nome, a))
        else:
            senza.append((a, nome))
    # prima quelli che avevano un numero gia' occupato, poi gli altri in ordine alfabetico
    senza.sort(key=lambda x: (not x[0].get("tvg-chno"), x[1].lower()))
    prossimo = max([1000] + [n for n in numeri if n > 1000]) + 1
    for i, (a, nome) in enumerate(senza):
        canali.append(scheda(prossimo + i, nome, a))
    canali.sort(key=lambda c: c["numero"])
    return len(nuovi)


def scrivi_stato(scelti):
    segni = {"ok": "✅", "ok (variante)": "🔁", "bloccato": "🔒", "incerto": "❔", "morto": "❌"}
    gruppi = {}
    for c, _, esito in scelti:
        gruppi.setdefault(c["gruppo"], []).append((c, esito))
    t = ["# Canali per categoria", "",
         "✅ risponde · 🔁 risponde con un indirizzo alternativo · 🔒 visibile solo dall'Italia, "
         "il controllo parte dall'estero e non può verificarlo · ❔ non ha risposto al controllo, da provare · ❌ indirizzo sparito", ""]
    t += [f"- [{g}](#{re.sub(r'[^\w -]', '', g.lower()).replace(' ', '-')}) ({len(v)})" for g, v in gruppi.items()]
    for g, v in gruppi.items():
        t += ["", f"## {g}", "", "| Numero | Canale | Stato |", "|---|---|---|"]
        t += [f"| {c['numero']} | {c['nome']} | {segni[e]} |" for c, e in v]
    with open(os.path.join(QUI, "CANALI.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(t) + "\n")
    for e in segni:
        print(f"{e}: {sum(x[2] == e for x in scelti)}")


def scheda(numero, nome, a):
    return {"numero": numero, "nome": nome, "gruppo": gruppo(nome),
            "id": a.get("tvg-id", ""), "logo": a.get("tvg-logo", "")}


def main():
    file_canali = os.path.join(QUI, "canali.json")
    canali = json.load(open(file_canali, encoding="utf-8"))
    vecchi = {}
    if os.path.exists(USCITA):
        for a, _, u in leggi(open(USCITA, encoding="utf-8").read()):
            vecchi[a.get("tvg-chno")] = u
    uno, due = scarica(FONTE_1), scarica(FONTE_2)
    film = scarica(FILM)
    solo_italia = {u for _, n, u in uno + film if "Ⓖ" in n}
    film = [(a, pulisci(n), u) for a, n, u in film]
    openit = [(a, pulisci(n), u) for a, n, u in scarica(OPEN)]
    margraz = scarica(MARGRAZ)
    tgr = [v for v in openit if "TGR" in v[1]]
    if not uno and not due:
        print("Nessuna fonte disponibile: tengo la lista che c'e' gia'.")
        return 0

    n_nuovi = aggiungi_nuovi(canali, uno)
    if n_nuovi:
        print("Canali nuovi:", n_nuovi)
        with open(file_canali, "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join("  " + json.dumps(c, ensure_ascii=False) for c in canali) + "\n]\n")

    scelti, conta = [], {"lista 1": 0, "lista 2": 0, "salvato": 0, "a mano": 0}
    for c in canali:
        if c.get("nascosto"):
            continue
        n, chiave = str(c["numero"]), norma(c["nome"])
        # "url" scritto a mano in canali.json: vince su tutto
        url, da = (c["url"], "a mano") if c.get("url") else (None, None)
        for a, nome, u in uno + tgr + film if not url else []:
            if norma(nome) == chiave and valido(u):
                url, da = u, "lista 1"
                break
        if not url:
            for a, nome, u in due:
                stesso = (c["id"] and a.get("tvg-id", "").split("@")[0].lower() == c["id"].lower()) or norma(nome) in (chiave, chiave + "hd")
                if stesso and valido(u, solo_editori=True):
                    url, da = u, "lista 2"
                    break
        if not url:
            url, da = vecchi.get(n), "salvato"
        if not url:
            print(f"SENZA INDIRIZZO: {n} {c['nome']}")
            continue
        if da != "lista 1":
            print(f"{n} {c['nome']}: preso da {da}")
        conta[da] += 1
        scelti.append([c, url, "non provato"])

    if os.environ.get("VERIFICA"):
        def controlla(voce):
            c, url, _ = voce
            voce[2] = prova(url)
            if voce[2] in ("morto", "incerto") and (url in solo_italia or c["gruppo"] == "TGR regionali"
                                       or nel_dominio(urlparse(url).hostname or "", EDITORI)):
                voce[2] = "bloccato"
            if voce[2] in ("morto", "incerto") and not c.get("url"):
                for v in cerca_varianti(c["nome"], (margraz, openit, due)):
                    if v != url and prova(v) == "ok":
                        voce[1], voce[2] = v, "ok (variante)"
                        break
        with ThreadPoolExecutor(40) as gruppo_lavoro:
            list(gruppo_lavoro.map(controlla, scelti))
        scrivi_stato(scelti)

    righe = [f'#EXTM3U x-tvg-url="{GUIDA}"']
    for c, url, _ in scelti:
        righe.append(f'#EXTINF:-1 tvg-name="{c["nome"]}" tvg-logo="{c["logo"]}" tvg-id="{c["id"]}" '
                     f'tvg-chno="{c["numero"]}" group-title="{c["gruppo"]}",{c["nome"]}')
        righe.append(url)
    if (len(righe) - 1) // 2 < len(vecchi) * 0.8:
        print("La nuova lista avrebbe molti canali in meno: tengo quella vecchia.")
        return 1
    with open(USCITA, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")
    print("Fatto:", conta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
