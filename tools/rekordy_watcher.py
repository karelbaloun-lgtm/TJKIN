#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rekordy_watcher.py — týdenní kontrola krajských rekordů jihočeských klubů.

Co dělá:
  1. Stáhne seznam závodů roku z vysledky.czechswimming.cz (lehký endpoint ?year=).
  2. Vyfiltruje bazénové plavecké závody z posledních N dní (default 7),
     u kterých jsou zveřejněné výsledky. Přeskočí dálkové plavání (poolLength null).
  3. Pro každý závod stáhne výsledky – přednostně LENEX (.lxf/.lef), PDF jen jako záloha.
  4. Z LENEXu vytáhne výkony jihočeských klubů (podle kódu i názvu klubu),
     určí délku bazénu (SCM = 25 m / LCM = 50 m).
  5. Porovná je s aktuálními rekordy v rekordy_kraj.html (ve STEJNÉ délce bazénu)
     napříč věkovými kategoriemi a vypíše návrhy na nové rekordy; výkony KIN
     navíc porovná s oddílovými rekordy v rekordy_kin.html. U závodů jen s PDF
     čte výkony z výsledkovky (formát Swim Meet Manager), nečitelné řádky vypíše.
  5b. Výkony Ely Kubálkové a Zoe Tůmové porovná s TOP10 v jejich profilech
     (ela_kub.html, zoe_tum.html) ve stejné délce bazénu; zlepšení rovnou zapíše
     (čas + body, přeřazení podle bodů, max. 10 řádků). LENEX i PDF.
  6. VŽDY přepíše datum "Data aktuální k ..." (rekordy_kraj.html i rekordy_kin.html) na dnešní (pokud není --no-date).
  7. Uloží stav (tools/rekordy_watcher_state.json) – datum běhu a ID závodů,
     u nichž ještě nebyly výsledky, aby je příští běh zkontroloval znovu.

Výstup je Markdown report na stdout. Skript sám NErediguje tabulky rekordů (profily
závodnic ano) ani necommituje bez --commit – návrhy je potřeba zkontrolovat a zanést ručně (viz report).

Použití:
    python tools/rekordy_watcher.py                 # report + aktualizace data
    python tools/rekordy_watcher.py --days 14       # širší okno
    python tools/rekordy_watcher.py --no-date       # neměnit HTML vůbec
    python tools/rekordy_watcher.py --comp 10635    # jen konkrétní závod (ladění)
    python tools/rekordy_watcher.py --commit        # bez návrhů na rekord: rovnou commit+push

Závod, u kterého se přes PENDING_MAX_DAYS dní neobjeví výsledky, se ze sledování
vyřadí (zmíní se v reportu).

Závislosti: standardní knihovna. pdfplumber jen volitelně pro záložní čtení PDF.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

# Report je v UTF-8 (Windows konzole / roura bývá cp1250).
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

API = "https://vysledky.czechswimming.cz/cz.zma.csps.portal.rest/api/public"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REKORDY_HTML = os.path.join(ROOT, "rekordy_kraj.html")
REKORDY_KIN_HTML = os.path.join(ROOT, "rekordy_kin.html")
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rekordy_watcher_state.json")

# Po kolika dnech bez zveřejněných výsledků přestat závod hlídat.
PENDING_MAX_DAYS = 21

# Jihočeské kluby – zkratka -> klíčová slova v názvu klubu (pro případ, že se
# LENEX kód liší od zkratky). Kód i název se porovnávají bez diakritiky, velkými.
JC_CLUBS = {
    "PKJH":  ["jindrich", "jindrichuv hradec"],
    "PLČB":  ["plavani ceske budejovice", "plavani cb"],
    "KIN":   ["koh-i-noor", "koh i noor", "tj kin"],
    "FEZKO": ["fezko"],
    "PKPí":  ["klub pisek", "plavecky klub pisek"],
    "TJTá":  ["tj tabor", "tabor z.s", "tabor, z.s"],
    # širší jihočeský okruh (v tabulkách rekordů se zatím nevyskytují, ale hlídáme):
    "ČKPK":  ["ceskokrumlovsky", "cesky krumlov"],
    "PlPra": ["plavani prachatice"],
}

STROKE_CZ = {
    "FREE": "volný způsob",
    "BACK": "znak",
    "BREAST": "prsa",
    "FLY": "motýlek",
    "MEDLEY": "pol. závod",
}

# Věkové kategorie na stránce (id -> lidský název doplní parser z tlačítek).
AGE_CATS = [
    (14, "cat__actvo_14_let"),
    (13, "cat__actvo_13_let"),
    (12, "cat__actvo_12_let"),
    (11, "cat__actvo_11_let"),
    (10, "cat__actvo_10_let"),
]


# --------------------------------------------------------------------------- utils
def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s: str) -> str:
    return strip_accents(s or "").upper().strip()


def http_get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "tjkin-rekordy-watcher/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def to_seconds(t: str) -> float | None:
    """'00:01:13.23' | '1:02,34' | '28,11' -> sekundy."""
    if not t:
        return None
    t = t.strip().replace(",", ".")
    if t in ("NT", "0", "0.0", "00:00:00.00", "99:99:99.99", "-"):
        return None
    parts = [p for p in t.split(":") if p != ""]
    try:
        if len(parts) == 3:
            h, m, s = parts
            return int(h) * 3600 + int(m) * 60 + float(s)
        if len(parts) == 2:
            m, s = parts
            return int(m) * 60 + float(s)
        return float(parts[0])
    except ValueError:
        return None


def fmt_cell_time(sec: float) -> str:
    """Sekundy -> formát tabulky rekordů: 'M:SS,ss' (i pod minutu jako '0:SS,ss')."""
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m}:{s:05.2f}".replace(".", ",")


# --------------------------------------------------------------- competitions list
def fetch_year_competitions(year: int) -> list[dict]:
    data = http_get(f"{API}/competitions?year={year}&month=1")
    return json.loads(data.decode("utf-8"))


def years_to_fetch(today: dt.date, days: int) -> list[int]:
    """API vrací jen jeden rok -> po Novém roce je potřeba i loňský seznam.

    Čekající závod mohl skončit až `days` dní před zařazením do fronty, kde pak
    smí být dalších PENDING_MAX_DAYS dní.
    """
    oldest = today - dt.timedelta(days=days + PENDING_MAX_DAYS)
    return list(range(oldest.year, today.year + 1))


def recent_pool_competitions(comps: list[dict], today: dt.date, days: int,
                             extra_ids: set[int]) -> list[dict]:
    lo = today - dt.timedelta(days=days)
    out = []
    for c in comps:
        if c.get("sport") != 1:  # 1 = plavání v bazénu
            continue
        pl = c.get("poolLength")
        if pl not in (25, 50):  # None = dálkové plavání apod.
            continue
        try:
            sd = dt.date.fromisoformat(c["startDate"][:10])
            ed = dt.date.fromisoformat(c["endDate"][:10])
        except (ValueError, KeyError, TypeError):
            continue
        in_window = ed >= lo and sd <= today
        if in_window or c.get("competitionId") in extra_ids:
            out.append({
                "id": c["competitionId"],
                "title": c.get("title", "").strip(),
                "start": sd.isoformat(),
                "end": ed.isoformat(),
                "pool": pl,
                "hasResults": bool(c.get("hasResults")),
            })
    out.sort(key=lambda x: x["start"])
    return out


def fetch_documents(comp_id: int) -> dict:
    return json.loads(http_get(f"{API}/competitions/{comp_id}/documents").decode("utf-8"))


def download_results(comp_id: int, docs: dict, dest_dir: str) -> tuple[str, str] | None:
    """Vrátí (cesta, 'lenex'|'pdf') nebo None. Přednost má LENEX."""
    types = {d.get("type"): d for d in docs.get("documents", [])}
    order = [
        ("C_FILE_LENEX_RESULTS", "lenex"),
        ("RESULTS_PDF", "pdf"),
    ]
    # záložní varianty výsledkového LENEXu (ne rozpis/přihlášky!) – jen jako
    # doplněk NA KONEC, aby nikdy nepředběhly C_FILE_LENEX_RESULTS.
    known = {t for t, _ in order}
    for t in types:
        if t and "LENEX" in t and "RESULT" in t and t not in known:
            order.append((t, "lenex"))
            known.add(t)
    for t, kind in order:
        if t not in types:
            continue
        url = f"{API}/competitions/{comp_id}/documents/{t}"
        try:
            blob = http_get(url)
        except Exception as e:  # noqa: BLE001
            print(f"  ! stažení {t} selhalo: {e}", file=sys.stderr)
            continue
        ext = "lxf" if kind == "lenex" else "pdf"
        path = os.path.join(dest_dir, f"{comp_id}.{ext}")
        with open(path, "wb") as fh:
            fh.write(blob)
        return path, kind
    return None


# ----------------------------------------------------------------- LENEX parsing
def _lenex_xml(path: str) -> bytes:
    with open(path, "rb") as fh:
        head = fh.read(4)
    if head[:2] == b"PK":
        with zipfile.ZipFile(path) as z:
            name = next((n for n in z.namelist() if n.lower().endswith((".lef", ".lxf", ".xml"))),
                        z.namelist()[0])
            return z.read(name)
    with open(path, "rb") as fh:
        return fh.read()


def parse_lenex(path: str) -> tuple[str, list[dict]]:
    """Vrátí (course, results). course: '25m bazén' / '50m bazén' / '?'."""
    root = ET.fromstring(_lenex_xml(path))
    tag = lambda e: e.tag.split("}")[-1]  # noqa: E731

    course = "?"
    for meet in root.iter():
        if tag(meet) == "MEET" and meet.get("course"):
            c = meet.get("course").upper()
            course = {"SCM": "25m bazén", "LCM": "50m bazén"}.get(c, "?")
            break

    events = {}
    for ev in root.iter():
        if tag(ev) != "EVENT":
            continue
        ss = [c for c in ev if tag(c) == "SWIMSTYLE"]
        if not ss:
            continue
        s = ss[0]
        events[ev.get("eventid")] = {
            "gender": ev.get("gender"),
            "dist": int(s.get("distance")),
            "relay": s.get("relaycount"),
            "stroke": s.get("stroke"),
        }

    results: list[dict] = []
    for club in root.iter():
        if tag(club) != "CLUB":
            continue
        code = club.get("code") or ""
        name = club.get("name") or ""
        abbr = match_jc_club(code, name)
        if not abbr:
            continue
        for ath in club.iter():
            if tag(ath) != "ATHLETE":
                continue
            first = (ath.get("firstname") or "").strip()
            last = (ath.get("lastname") or "").strip()
            by = (ath.get("birthdate") or "")[:4]
            if not by.isdigit():
                continue
            for res in ath.iter():
                if tag(res) != "RESULT":
                    continue
                ev = events.get(res.get("eventid"))
                if not ev or (ev["relay"] and ev["relay"] != "1"):
                    continue
                status = (res.get("status") or "").upper()
                if status in ("DSQ", "DNS", "DNF", "SICK", "WDR"):
                    continue
                sec = to_seconds(res.get("swimtime"))
                if sec is None:
                    continue
                pts = res.get("points") or ""
                results.append({
                    "club": abbr, "club_name": name,
                    "first": first, "last": last, "birthyear": int(by),
                    "gender": "Muži" if ev["gender"] == "M" else "Ženy",
                    "dist": ev["dist"], "stroke": ev["stroke"],
                    "sec": sec, "swimtime": res.get("swimtime"),
                    "points": int(pts) if pts.isdigit() and int(pts) > 0 else None,
                })
    return course, results


def match_jc_club(code: str, name: str) -> str | None:
    ncode, nname = norm(code), norm(name)
    for abbr, keys in JC_CLUBS.items():
        if ncode == norm(abbr):
            return abbr
        if any(norm(k) in nname for k in keys):
            return abbr
    return None


# ------------------------------------------------------------------ PDF fallback
def pdf_text(path: str) -> str | None:
    try:
        import pdfplumber  # type: ignore
    except ImportError:
        return None
    text = ""
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            text += (p.extract_text() or "") + "\n"
    return text


_PDF_STROKES = [  # (regex, LENEX stroke) pro hlavičky disciplín v PDF
    (r"voln\w* zp", "FREE"), (r"znak", "BACK"), (r"prsa", "BREAST"),
    (r"mot[ýy]l", "FLY"), (r"polohov", "MEDLEY"),
]
_PDF_TIME = r"\d{1,2}:\d\d[,.]\d\d|\d\d[,.]\d\d"


def parse_pdf_results(path: str) -> tuple[list[dict], list[str]] | None:
    """Z PDF výsledkovky (formát Swim Meet Manager apod.) vytáhne výkony jihočeských klubů.

    Disciplína a pohlaví se berou z poslední hlavičky typu '1) 800 Volný způsob Ženy';
    štafety se přeskakují. Vrací (výsledky ve stejném tvaru jako parse_lenex,
    řádky JČ klubů, které nešly přečíst) nebo None, když chybí pdfplumber.
    """
    text = pdf_text(path)
    if text is None:
        return None
    clubs = "|".join(re.escape(a) for a in JC_CLUBS)
    # za klubem může být mezičas (a/nebo '-') a teprve pak výsledný čas -> bere se poslední čas
    # pořadí chybí u dělených míst (shodný čas) -> nepovinné
    line_re = re.compile(rf"^(?:\d+\.\s+)?([^\d\s].+?)\s+((?:19|20)\d\d)\b.*?\s({clubs})\s+"
                         rf"(?:(?:{_PDF_TIME}|-)\s+)*({_PDF_TIME})(?:\s+(\d{{1,4}})\b)?")
    head_re = re.compile(r"(?<![\d:,.])(\d{2,4})\s*m?\s+(" + "|".join(r for r, _ in _PDF_STROKES) + ")", re.I)
    club_re = re.compile(rf"\s({clubs})\s+({_PDF_TIME})")
    results, unparsed, cur = [], [], None
    for line in text.splitlines():
        line = line.strip()
        if re.search(r"\d\s*[x×]\s*\d{2,3}", line):  # štafeta
            cur = False
            continue
        hm = head_re.search(line)
        if hm and not re.search(_PDF_TIME, line):
            stroke = next(s for r, s in _PDF_STROKES if re.match(r, hm.group(2), re.I))
            nl = norm(line)
            if re.search(r"NOHY|NOHAMA|PLOUTV|DESK|PADDL|SKOK|STAFET", nl):  # nerekordové disciplíny
                cur = False
                continue
            gender = ("Ženy" if re.search(r"ZENY|ZACKY|DIVKY|JUNIORKY", nl)
                      else "Muži" if re.search(r"MUZI|ZACI|CHLAPCI|JUNIORI", nl) else None)
            cur = (int(hm.group(1)), stroke, gender)
            continue
        if cur is False or not club_re.search(line) or re.search(r"\b(DSQ|DNS|DNF|DIS)\b", line):
            continue  # cur False = štafeta / nerekordová disciplína
        m = line_re.search(line)
        if not m or not cur or not cur[2]:
            unparsed.append(line)
            continue
        sec = to_seconds(m.group(4))
        if sec is None:
            continue
        if not 0.4 <= sec / cur[0] <= 4.0:  # nesmyslná rychlost = špatně přečtený řádek/hlavička
            unparsed.append(line)
            continue
        toks = m.group(1).split()
        n_last = next((i for i, t in enumerate(toks) if t != t.upper()), len(toks)) or 1
        results.append({
            "club": m.group(3), "club_name": m.group(3),
            "last": " ".join(toks[:n_last]), "first": " ".join(toks[n_last:]),
            "birthyear": int(m.group(2)), "gender": cur[2],
            "dist": cur[0], "stroke": cur[1], "sec": sec, "swimtime": m.group(4),
            "points": int(m.group(5)) if m.group(5) and int(m.group(5)) > 0 else None,
        })
    return results, unparsed


# --------------------------------------------------------------- records parsing
def load_records(html_path: str) -> tuple[dict, dict]:
    doc = open(html_path, encoding="utf-8").read()
    btn = dict(re.findall(r"showCat\('([^']+)',this\)\">([^<]+)</button>", doc))
    parts = re.split(r'<section class="rekordy-cat" id="([^"]+)"', doc)
    records: dict[tuple, tuple] = {}
    catname: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        catid = parts[i]
        chunk = parts[i + 1].split("</section>")[0]
        catname[catid] = btn.get(catid, catid)
        for gm in re.finditer(r'<h2 class="gender-nadpis">([^<]+)</h2>(.*?)(?=<h2 class="gender-nadpis">|$)',
                              chunk, re.S):
            gender = gm.group(1).strip()
            for pm in re.finditer(r'<h3 class="pool-nadpis">([^<]+)</h3>(.*?)</table>', gm.group(2), re.S):
                pool = pm.group(1).strip()
                for row in re.findall(r"<tr[^>]*>(.*?)</tr>", pm.group(2), re.S):
                    tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
                    if len(tds) != 5:
                        continue
                    clean = lambda x: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", x)).strip()  # noqa: E731
                    disc = clean(tds[0])
                    tstr = clean(tds[1])
                    sec = to_seconds(tstr)
                    if sec is None:
                        continue
                    if clean(tds[3]).startswith("*"):
                        # rekordy_kin.html: Disciplína | Čas | Jméno | Roč. | Body
                        club, yr = "KIN", clean(tds[3])
                    else:
                        # rekordy_kraj.html: Disciplína | Čas | Jméno | Oddíl | Roč.
                        club, yr = clean(tds[3]).replace("KIN KIN", "KIN"), clean(tds[4])
                    records[(catid, gender, pool, disc)] = (
                        sec, tstr, clean(tds[2]), club, yr.lstrip("*"),
                    )
    return records, catname


def eligible_cats(age: int) -> list[str]:
    # Věkové kategorie se nepřekrývají – mladší plavec nezaplave rekord starší kategorie
    # (do ní ročníkem nepatří). Jen Open je pro všechny.
    cats = ["cat_open"]
    if 17 <= age <= 18:
        cats.append("cat_star___junio_i")
    if 15 <= age <= 16:
        cats.append("cat_mlad___junio_i")
    for amax, cid in AGE_CATS:
        if age == amax:
            cats.append(cid)
    if age <= 9:
        cats.append("cat_9_let_a_mlad__")
    return cats


def discipline_name(dist: int, stroke: str) -> str:
    return f"{dist} m {STROKE_CZ[stroke]}"


def compare(results: list[dict], course: str, records: dict, catname: dict,
            comp_year: int) -> list[dict]:
    # nejlepší čas závodníka na disciplínu (více rozplaveb / rozjížděk)
    best: dict[tuple, dict] = {}
    for r in results:
        key = (r["club"], r["last"], r["first"], r["birthyear"], r["gender"], r["dist"], r["stroke"])
        if key not in best or r["sec"] < best[key]["sec"]:
            best[key] = r

    hits = []
    for r in best.values():
        disc = discipline_name(r["dist"], r["stroke"])
        age = comp_year - r["birthyear"]
        for cid in eligible_cats(age):
            rec = records.get((cid, r["gender"], course, disc))
            row = {
                "cat": catname.get(cid, cid), "cat_id": cid,
                "gender": r["gender"], "pool": course, "disc": disc,
                "name": f"{r['first']} {r['last']}", "club": r["club"],
                "birthyear": r["birthyear"], "new_time": r["swimtime"],
                "new_cell": fmt_cell_time(r["sec"]), "points": r.get("points"),
            }
            if rec is None:
                row["kind"] = "chybí řádek v tabulce"
                row["old"] = None
                hits.append(row)
            elif r["sec"] < rec[0] - 1e-6:
                row["kind"] = "překonání"
                row["old"] = f"{rec[1]} ({rec[2]}, {rec[3]} *{rec[4]})"
                row["delta"] = rec[0] - r["sec"]
                hits.append(row)
    hits.sort(key=lambda x: (x["pool"], x["gender"], x["cat_id"], x["disc"]))
    return hits


# ---------------------------------------------------------------- athlete profiles
# Profilové stránky závodnic s tabulkami TOP10 (25m / 50m), řazenými podle bodů.
PROFILES = [
    {"file": "ela_kub.html", "first": "Ela", "last": "KUBÁLKOVÁ", "birthyear": 2014},
    {"file": "zoe_tum.html", "first": "Zoe", "last": "TŮMOVÁ", "birthyear": 2014},
]
PROFILE_STROKE = {
    "FREE": "volný způsob", "BACK": "znak", "BREAST": "prsa",
    "FLY": "motýlek", "MEDLEY": "polohový závod",
}
PROFILE_TOP = 10


def profile_disc(dist: int, stroke: str) -> str:
    return f"{dist} m {PROFILE_STROKE[stroke]}"


def is_profile_athlete(prof: dict, first: str, last: str, birthyear: int) -> bool:
    return (norm(last) == norm(prof["last"]) and norm(first).startswith(norm(prof["first"]))
            and birthyear == prof["birthyear"])


_TR_RE = re.compile(r"[ \t]*<tr\b.*?</tr>", re.S)
_TAG_RE = re.compile(r'<span class="tag\b[^"]*">[^<]*</span>')
PROFILE_BAR_MAX = 600  # pruh s body: šířka = body / 600 (549 b. -> 91.5 %)


def _parse_profile_row(html: str) -> dict | None:
    """Řádek TOP10 nezávisle na konkrétním HTML: 1. buňka = disciplína, span.v-cas = čas,
    span.fina / span.fina-num = body. Původní HTML se drží a upravuje na místě."""
    d = re.search(r"<td[^>]*>\s*([^<]+?)\s*</td>", html)
    t = re.search(r'class="v-cas">\s*([^<]+?)\s*<', html)
    p = re.search(r'class="fina(?:-num)?">\s*(\d+)', html)
    if not (d and t and p):
        return None
    sec = to_seconds(t.group(1))
    if sec is None:
        return None
    return {"disc": d.group(1), "time": t.group(1), "sec": sec, "pts": int(p.group(1)), "html": html}


def _set_profile_row(row: dict, disc: str, time: str, sec: float, pts: int, drop_tags: bool) -> None:
    h = row["html"]
    h = re.sub(r"(<td[^>]*>\s*)[^<]+?(\s*</td>)", lambda m: m.group(1) + disc + m.group(2), h, count=1)
    h = re.sub(r'(class="v-cas">\s*)[^<]+?(\s*<)', lambda m: m.group(1) + time + m.group(2), h, count=1)
    h = re.sub(r'(class="fina(?:-num)?">\s*)\d+', lambda m: m.group(1) + str(pts), h, count=1)
    h = re.sub(r'(fina-bar-fill"\s+style="width:\s*)[\d.]+%',
               lambda m: m.group(1) + f"{min(100.0, pts * 100 / PROFILE_BAR_MAX):.1f}%", h, count=1)
    if drop_tags:
        h = _TAG_RE.sub("", h)
    row.update(disc=disc, time=time, sec=sec, pts=pts, html=h)


def _profile_tables(doc: str):
    """Vrátí [(pool, (start, end) obsahu tabulky, řádky | None)]. None = tabulce nerozumím."""
    out = []
    for m in re.finditer(r'Nejlepší výkony – (25m|50m) bazén</div>\s*<table class="vysledky-tabulka">'
                         r'(.*?)</table>', doc, re.S):
        trs = _TR_RE.findall(m.group(2))
        rows = [_parse_profile_row(h) for h in trs]
        ok = rows and all(rows) and len(trs) == m.group(2).count("<tr")
        out.append((f"{m.group(1)} bazén", m.span(2), rows if ok else None))
    return out


def update_profiles(perf: dict[str, list[dict]]) -> tuple[list[str], list[str], list[str]]:
    """perf: soubor -> [{pool, dist, stroke, sec, points, comp}].

    Zlepšení v TOP10 rovnou zapíše do profilu (čas + body, přeřazení podle bodů).
    Formát řádků se zachovává: mění se jen čas, body a šířka pruhu; nová disciplína
    vznikne kopií posledního řádku. Tabulku, které parser nerozumí, nechá být a ohlásí.
    Vrací (změněné soubory, řádky reportu, řádky k ruční kontrole).
    """
    changed, report, manual = [], [], []
    for prof in PROFILES:
        items = perf.get(prof["file"], [])
        if not items:
            continue
        who = f"{prof['first']} {prof['last']}"
        path = os.path.join(ROOT, prof["file"])
        doc = open(path, encoding="utf-8", newline="").read()  # zachovat CRLF/LF
        eol = "\r\n" if "\r\n" in doc else "\n"
        tables = _profile_tables(doc)
        if len(tables) != 2:
            manual.append(f"{who}: v `{prof['file']}` nenalezeny obě tabulky TOP10 (25m + 50m) "
                          f"– profil NEupraven, zkontrolovat ručně")
            continue
        new_doc, offset, touched = doc, 0, False
        for pool, (a, b), rows in tables:
            best: dict[str, dict] = {}
            for it in items:
                if it["pool"] != pool or it["dist"] is None:
                    continue
                d = profile_disc(it["dist"], it["stroke"])
                if d not in best or it["sec"] < best[d]["sec"]:
                    best[d] = it
            if not best:
                continue
            if rows is None:
                manual.append(f"{who} – {pool}: tabulce TOP10 nerozumím (změnil se formát HTML?) "
                              f"– NEupraveno, výkony zkontrolovat ručně: "
                              + ", ".join(f"{d} {fmt_cell_time(it['sec'])}" for d, it in best.items()))
                continue
            tchanged = False
            for d, it in best.items():
                t = fmt_cell_time(it["sec"])
                row = next((r for r in rows if r["disc"] == d), None)
                if row and it["sec"] >= row["sec"] - 1e-6:
                    continue
                if not row and len(rows) >= PROFILE_TOP and \
                        (it["points"] is None or it["points"] <= min(r["pts"] for r in rows)):
                    continue  # do TOP10 se nevejde
                if it["points"] is None:
                    manual.append(f"{who} – {pool}, {d}: {t} ({it['comp']}) "
                                  f"je lepší než TOP10, ale chybí body → doplnit ručně")
                    continue
                if row:
                    report.append(f"{who} – {pool}, {d}: {row['time']} → **{t}** "
                                  f"({it['points']} b., {it['comp']})"
                                  + (" – zkontrolovat tagy" if _TAG_RE.search(row["html"]) else ""))
                    _set_profile_row(row, d, t, it["sec"], it["points"], drop_tags=False)
                else:
                    report.append(f"{who} – {pool}, {d}: nově v TOP10 **{t}** "
                                  f"({it['points']} b., {it['comp']})")
                    new_row = dict(rows[-1])
                    _set_profile_row(new_row, d, t, it["sec"], it["points"], drop_tags=True)
                    rows.append(new_row)
                tchanged = True
            if tchanged:
                rows.sort(key=lambda r: -r["pts"])
                for r in rows[PROFILE_TOP:]:
                    report.append(f"{who} – {pool}: z TOP10 vypadl {r['disc']} {r['time']} ({r['pts']} b.)")
                del rows[PROFILE_TOP:]
                inner = doc[a:b]
                trs = list(_TR_RE.finditer(inner))
                body = inner[:trs[0].start()] + eol.join(r["html"] for r in rows) + inner[trs[-1].end():]
                new_doc = new_doc[:a + offset] + body + new_doc[b + offset:]
                offset += len(body) - (b - a)
                touched = True
        if touched:
            open(path, "w", encoding="utf-8", newline="").write(new_doc)
            changed.append(path)
    return changed, report, manual


# ---------------------------------------------------------------------- date bump
def bump_date(html_path: str, today: dt.date) -> str | None:
    doc = open(html_path, encoding="utf-8", newline="").read()  # zachovat CRLF/LF
    new = f"Data aktuální k {today.day}. {today.month}. {today.year}"
    doc2, n = re.subn(r"Data aktuální k \d{1,2}\. \d{1,2}\. \d{4}", new, doc)
    if n == 0:
        return None
    if doc2 != doc:
        open(html_path, "w", encoding="utf-8", newline="").write(doc2)
    return new


# ---------------------------------------------------------------------- state
def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            return json.loads(open(STATE_FILE, encoding="utf-8").read())
        except (ValueError, OSError):
            pass
    return {"last_run": None, "pending_result_ids": []}


def save_state(state: dict) -> None:
    open(STATE_FILE, "w", encoding="utf-8", newline="\n").write(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------------- git
def git_commit_push(paths: list[str], message: str) -> tuple[str, str] | None:
    """Stage daných cest, commit + push. None = nic ke commitu."""
    def run(*args):
        return subprocess.run(["git", "-C", ROOT, *args],
                              capture_output=True, text=True, encoding="utf-8")

    run("add", "--", *paths)
    if run("diff", "--cached", "--quiet", "--", *paths).returncode == 0:
        return None
    c = run("commit", "-m", message, "--", *paths)
    if c.returncode != 0:
        return "commit", (c.stderr or c.stdout).strip()
    p = run("push")
    if p.returncode != 0:
        return "push", (p.stderr or p.stdout).strip()
    return "ok", message


# ---------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=7, help="okno zpět ve dnech (default 7)")
    ap.add_argument("--no-date", action="store_true", help="neaktualizovat datum v HTML")
    ap.add_argument("--comp", type=int, action="append", help="zkontrolovat jen daný závod (lze víckrát)")
    ap.add_argument("--commit", action="store_true",
                    help="pokud nejsou návrhy na rekord: git add/commit/push rekordy_kraj/kin.html, profilů a stavu")
    ap.add_argument("--tmp", default=os.path.join(ROOT, ".rekordy_tmp"), help="adresář pro stažené soubory")
    args = ap.parse_args()

    today = dt.date.today()
    os.makedirs(args.tmp, exist_ok=True)
    state = load_state()

    # {id (str): datum prvního zařazení do fronty}; migrace ze starého seznamu ID.
    pending_since: dict[str, str] = dict(state.get("pending_since", {}))
    for pid in state.get("pending_result_ids", []):
        pending_since.setdefault(str(pid), today.isoformat())

    expired: dict[str, str] = {}
    for pid, since in list(pending_since.items()):
        try:
            d = dt.date.fromisoformat(since)
        except ValueError:
            d = today
        if (today - d).days > PENDING_MAX_DAYS:
            expired[pid] = since
            pending_since.pop(pid, None)
    pending = {int(p) for p in pending_since}

    print(f"# Kontrola krajských rekordů – {today.day}. {today.month}. {today.year}\n")

    if expired:
        for pid, since in sorted(expired.items(), key=lambda x: int(x[0])):
            print(f"- **{pid}** – přes {PENDING_MAX_DAYS} dní bez výsledků "
                  f"(čeká se od {since}) → vyřazeno ze sledování")

    comps_raw = []
    for year in years_to_fetch(today, args.days):
        try:
            comps_raw += fetch_year_competitions(year)
        except Exception as e:  # noqa: BLE001
            print(f"**CHYBA:** nepodařilo se stáhnout seznam závodů {year}: {e}")

    if args.comp:
        wanted = set(args.comp)
        comps = [{
            "id": c["competitionId"], "title": c.get("title", "").strip(),
            "start": c["startDate"][:10], "end": c["endDate"][:10],
            "pool": c.get("poolLength"), "hasResults": bool(c.get("hasResults")),
        } for c in comps_raw if c["competitionId"] in wanted]
    else:
        comps = recent_pool_competitions(comps_raw, today, args.days, pending)

    if not comps:
        print("_V zadaném okně nebyl nalezen žádný bazénový plavecký závod._\n")

    checked, all_hits, all_kin_hits, new_pending = [], [], [], []
    # čekající závody, které v seznamu chybí (např. výpadek API), nesmí z fronty tiše zmizet
    missing = sorted(pending - {c["id"] for c in comps}) if not args.comp else []
    if missing:
        print(f"- Čekající závody nenalezené v seznamu (zůstávají ve frontě): {', '.join(map(str, missing))}")
        new_pending.extend(missing)
    pdf_manual: list[tuple[str, list[str]]] = []
    records, catname = load_records(REKORDY_HTML)
    kin_records, kin_catname = load_records(REKORDY_KIN_HTML)
    profile_perf: dict[str, list[dict]] = {}
    for c in comps:
        label = f"**{c['id']}** – {c['title']} ({c['start']}"
        label += f"–{c['end']}" if c["end"] != c["start"] else ""
        label += f", {c['pool']}m)"
        if not c["hasResults"]:
            print(f"- {label}: výsledky zatím nezveřejněny – zkontroluje se příště")
            new_pending.append(c["id"])
            continue
        try:
            docs = fetch_documents(c["id"])
            got = download_results(c["id"], docs, args.tmp)
        except Exception as e:  # noqa: BLE001
            print(f"- {label}: chyba při stahování dokumentů: {e}")
            new_pending.append(c["id"])
            continue
        if not got:
            print(f"- {label}: nenalezeny výsledkové soubory (LENEX ani PDF)")
            new_pending.append(c["id"])
            continue
        path, kind = got
        pool_from_meta = f"{c['pool']}m bazén"
        if kind == "pdf":
            parsed = parse_pdf_results(path)
            if parsed is None:
                checked.append((c, "pdf", 0))
                print(f"- {label}: **jen PDF** a chybí pdfplumber – nutná ruční kontrola")
                continue
            results, unparsed = parsed
            course, src = pool_from_meta, "jen PDF"
            if unparsed:
                pdf_manual.append((label, unparsed))
        else:
            try:
                course, results = parse_lenex(path)
            except Exception as e:  # noqa: BLE001
                print(f"- {label}: chyba při parsování LENEXu: {e}")
                new_pending.append(c["id"])
                continue
            if course == "?":
                course = pool_from_meta
            src = "LENEX OK"
        comp_year = int(c["start"][:4])
        hits = compare(results, course, records, catname, comp_year)
        kin_hits = compare([r for r in results if r["club"] == "KIN"], course,
                           kin_records, kin_catname, comp_year)
        clubs_present = sorted({r["club"] for r in results})
        checked.append((c, course, len(clubs_present)))
        found = []
        if hits:
            found.append(f"**{len(hits)} návrh(ů) na krajský rekord**")
        if kin_hits:
            found.append(f"**{len(kin_hits)} návrh(ů) na rekord KIN**")
        print(f"- {label}: {src}, bazén {course}, "
              f"jihočeská účast: {', '.join(clubs_present) or 'žádná'}, "
              f"{', '.join(found) or 'bez nových rekordů'}")
        all_hits.extend(hits)
        all_kin_hits.extend(kin_hits)
        for r in results:
            for prof in PROFILES:
                if r["gender"] == "Ženy" and r["stroke"] in PROFILE_STROKE \
                        and is_profile_athlete(prof, r["first"], r["last"], r["birthyear"]):
                    profile_perf.setdefault(prof["file"], []).append(
                        {"pool": course, "dist": r["dist"], "stroke": r["stroke"], "sec": r["sec"],
                         "points": r.get("points"), "comp": f"{c['title']}, {c['start']}"})

    def print_hits(hits: list[dict], what: str, with_points: bool) -> None:
        if not hits:
            print(f"_Žádné._ Žádný výkon nepřekonal stávající {what} ve stejné délce bazénu.\n")
            return
        pts_h, pts_s = (" Body |", "---|") if with_points else ("", "")
        print(f"| Kategorie | Pohlaví | Bazén | Disciplína | Nový čas |{pts_h} Závodník/ce | Klub | Roč. | Stávající rekord |")
        print(f"|---|---|---|---|---|{pts_s}---|---|---|---|")
        for h in hits:
            old = h["old"] if h["old"] else f"_{h['kind']}_"
            pts = f" {h['points'] or '?'} |" if with_points else ""
            print(f"| {h['cat']} | {h['gender']} | {h['pool']} | {h['disc']} | "
                  f"**{h['new_cell']}** |{pts} {h['name']} | {h['club']} | *{h['birthyear']} | {old} |")
        print("\n> Pozn.: věková způsobilost je jen orientační (věk = rok závodu − ročník); "
              "před zápisem ověřit kategorii ručně. Skript tabulky rekordů needituje.\n")

    if pdf_manual:
        print("\n## PDF řádky k ruční kontrole\n")
        print("_Jihočeské výkony, u kterých se z PDF nepodařilo určit disciplínu/pohlaví/čas:_\n")
        for label, rows in pdf_manual:
            print(f"- {label}:")
            for ln in rows[:40]:
                print(f"    - `{ln}`")

    # ---- souhrn návrhů
    print("\n## Návrhy na nové krajské rekordy (rekordy_kraj.html)\n")
    print_hits(all_hits, "krajský rekord", with_points=False)
    print("## Návrhy na nové rekordy KIN (rekordy_kin.html)\n")
    print_hits(all_kin_hits, "oddílový rekord KIN", with_points=True)

    # ---- profily závodnic
    print("## Profily závodnic (TOP10)\n")
    prof_changed, prof_report, prof_manual = update_profiles(profile_perf)
    if not profile_perf:
        print("_Ela ani Zoe v kontrolovaných výsledcích nestartovaly._\n")
    elif not prof_report and not prof_manual:
        print("_Žádný čas nepřekonal stávající TOP10 v profilech._\n")
    for ln in prof_report:
        print(f"- {ln}")
    for ln in prof_manual:
        print(f"- ⚠ {ln}")
    if prof_changed:
        print(f"\nUpraveno: {', '.join(os.path.basename(p) for p in prof_changed)}\n")
    elif prof_report or prof_manual:
        print()

    # ---- datum
    print("## Aktualizace data\n")
    if args.no_date:
        print("_Přeskočeno (--no-date)._\n")
    else:
        for html in (REKORDY_HTML, REKORDY_KIN_HTML):
            res = bump_date(html, today)
            if res:
                print(f"- `{os.path.basename(html)}`: „{res}“")
            else:
                print(f"- **CHYBA:** v `{os.path.basename(html)}` nebyl řádek „Data aktuální k …“ nalezen.")
        print()

    # ---- stav
    commit_msg = (f"chore: aktualizovat datum kontroly rekordů (kraj + KIN) – "
                  f"{today.day}. {today.month}. {today.year}")
    # --comp zkoumá jen vybrané závody, nikoli celé okno -> nesmí přepsat frontu
    # čekajících závodů (jinak by o ně "zapomněl").
    if args.comp:
        print("## Commit\n")
        print("_Přeskočeno (--comp je jen ruční ladění, stav se neukládá)._\n")
    else:
        new_since = {str(pid): pending_since.get(str(pid), today.isoformat())
                     for pid in set(new_pending)}
        state["last_run"] = today.isoformat()
        state["pending_result_ids"] = sorted(int(p) for p in new_since)
        state["pending_since"] = new_since
        save_state(state)

        # ---- commit
        print("## Commit\n")
        if not args.commit:
            print(f"_Přeskočeno (bez --commit)._ Navržená zpráva: `{commit_msg}`\n")
        elif all_hits or all_kin_hits:
            print("_Vynecháno – jsou návrhy na nové rekordy. Zkontroluj je, zanes do "
                  "`rekordy_kraj.html` / `rekordy_kin.html` a commitni ručně "
                  "(i s datem a upravenými profily)._\n")
        else:
            if prof_changed:
                commit_msg = (f"data: aktualizovat profily závodnic (TOP10) a datum kontroly rekordů – "
                              f"{today.day}. {today.month}. {today.year}")
            res = git_commit_push([REKORDY_HTML, REKORDY_KIN_HTML, STATE_FILE, *prof_changed], commit_msg)
            if res is None:
                print("_Nic ke commitu – v souborech není žádná změna._\n")
            elif res[0] == "ok":
                print(f"Commitnuto a pushnuto: `{commit_msg}`\n")
            else:
                print(f"**CHYBA při `git {res[0]}`:** {res[1]}\n")

    # ---- shrnutí pro report
    print("## Shrnutí\n")
    print(f"- Zkontrolováno závodů: {len(checked)}")
    for c, course, nclubs in checked:
        print(f"  - {c['id']} – {c['title']} · {course} · jihočeských klubů: {nclubs}")
    if new_pending:
        print(f"- Čeká na výsledky (příští běh): {', '.join(map(str, sorted(set(new_pending))))}")
    if expired:
        print(f"- Vyřazeno (přes {PENDING_MAX_DAYS} dní bez výsledků): "
              f"{', '.join(sorted(expired, key=int))}")
    print(f"- Návrhů na krajský rekord: {len(all_hits)}")
    print(f"- Návrhů na rekord KIN: {len(all_kin_hits)}")
    if not args.commit and not args.comp:
        print("\n> Commit: pokud jsou návrhy prázdné -> "
              f"`{commit_msg}`")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
