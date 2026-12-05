"""betrush (betrush.com/, /picks.html) – lista „Active picks” typerów betrush.

Wiersz: <td class="picktooltip"><img sports/...png> DD-MM <img flags/kraj.png> <a href="pick,Slug,ID.html">Gosp - Gość</a>
        <span class="picktext">typ, kurs @ bukmacher</span><span class="thepick">typ [m_won/m_lost]</span></td>
        <td class="right_td"><a href="tipster,N.html">typer</a></td>
Nazwy drużyn bywają ucięte („..”) – wtedy pełne bierzemy ze sluga linku. Data bez roku i bez godziny.
Na liście są też już rozliczone typy (✓/✗) – zostawiamy je z polem rozliczenie ('W'/'L').
Strony statystyk typera (tipster,N.html) nie mają listy typów → [].
"""
import re
import html as _html
import datetime as dt

from ._wspolne_weryf import typ_z_tekstu, _norm

ZRODLO = 'betrush'

SPORTY = {'soccer': 'pilka', 'football': 'pilka', 'tennis': 'tenis', 'basketball': 'kosz', 'handball': 'reczna',
          'hockey': 'hokej', 'icehockey': 'hokej', 'volleyball': 'siatka', 'amfootball': 'futbol_am',
          'baseball': 'baseball', 'esports': 'esport', 'rugby': 'rugby', 'boxing': 'boks', 'mma': 'mma',
          'darts': 'darts', 'snooker': 'snooker', 'cricket': 'krykiet', 'tabletennis': 'tenis_stolowy'}

_SEP = re.compile(r'\s+(?:-|–|—|vs\.?|v)\s+', re.I)
_SEP2 = re.compile(r'(?<=[^\s\d])-(?=[^\s\d])')


def _txt(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    return re.sub(r'\s+', ' ', _html.unescape(s)).strip()


def _rok(ddmm, data):
    try:
        d, m = [int(x) for x in ddmm.split('-')]
        ref = dt.date.fromisoformat(data[:10])
        best = None
        for y in (ref.year - 1, ref.year, ref.year + 1):
            try:
                c = dt.date(y, m, d)
            except ValueError:
                continue
            if best is None or abs((c - ref).days) < abs((best - ref).days):
                best = c
        return best.isoformat() if best else None
    except Exception:
        return None


def _druzyny(disp, slug):
    disp = disp.strip()
    parts = _SEP.split(disp, maxsplit=1)
    if len(parts) != 2 and len(_SEP2.findall(disp)) == 1:
        parts = _SEP2.split(disp)
    h = a = None
    if len(parts) == 2:
        h, a = parts[0].strip(), parts[1].strip()
    full = None
    if slug:
        # separatory w slugu: '___' (" - "), '_vs_', '_—_'; bywa też bez separatora
        m = re.split(r'___|_vs_|_v_|_—_|_–_', slug, maxsplit=1)
        if len(m) == 2:
            fh, fa = m[0].replace('_', ' ').strip(), m[1].replace('_', ' ').strip()
            if not h or h.endswith('..') or not a or a.endswith('..'):
                return fh, fa
            return h, a
        full = slug.replace('_', ' ').strip()
    if h and a and (h.endswith('..') or a.endswith('..')) and full:
        hh = h.rstrip('.').strip()
        if not h.endswith('..') and _norm(full).startswith(_norm(hh)):
            # odetnij gospodarza ze sluga (po słowach)
            n = len(hh.split())
            fa = ' '.join(full.split()[n:])
            if fa:
                return h, fa
        if h.endswith('..') and a and not a.endswith('..') and _norm(full).endswith(_norm(a)):
            n = len(a.split())
            fh = ' '.join(full.split()[:-n])
            if fh:
                return fh, a
    return (h.rstrip('.').strip() if h else None), (a.rstrip('.').strip() if a else None)


def parse(html: str, data: str) -> list:
    out = []
    try:
        wiersze = re.findall(r'<tr>\s*<td class="picktooltip">(.*?)</td>\s*<td class="right_td">(.*?)</td>', html or '', re.S)
    except Exception:
        return []
    for td, td2 in wiersze:
        try:
            sp = re.search(r'sports/([a-z_]+)\.png', td)
            sport = SPORTY.get(sp.group(1), sp.group(1)) if sp else None
            dm = re.search(r'(\d{2}-\d{2})', re.sub(r'<[^>]+>', ' ', td))
            kraj = re.search(r'flags/([a-z_]+)\.png', td)
            link = re.search(r'<a href="pick,([^"]*?),(\d+)\.html">(.*?)</a>', td, re.S)
            if not link:
                continue
            slug, pid, disp = _html.unescape(link.group(1)), link.group(2), _txt(link.group(3))
            pt = re.search(r'<span class="picktext">(.*?)</span>', td, re.S)
            tp = re.search(r'<span class="thepick">(.*?)(?:<span class="m_|</span>)', td, re.S)
            ptxt = _txt(pt.group(1)) if pt else ''
            typ_raw = _txt(tp.group(1)) if tp else re.sub(r',\s*[\d.]+\s*@.*$', '', ptxt)
            km = re.search(r',\s*(\d+(?:\.\d+)?)\s*@\s*(.*)$', ptxt)
            kurs = float(km.group(1)) if km else None
            if kurs is not None and kurs <= 1:
                kurs = None
            buk = km.group(2).strip() if km else None
            rozl = 'W' if 'm_won' in td else ('L' if 'm_lost' in td else None)
            if rozl is None and re.search(r'class="m_(void|push|draw)', td):
                rozl = 'V'
            h, a = _druzyny(disp, slug)
            typer = _txt(td2) or None
            pick = typ_raw.rstrip('.').strip()
            typ = typ_z_tekstu(pick, h, a)
            if typ is None and typ_raw.endswith('..') and h and a:
                # ucięta nazwa drużyny w typie, np. "Cairns Taipans.."
                np_ = _norm(pick)
                if np_ and len(np_) >= 4:
                    if _norm(h).startswith(np_) and not _norm(a).startswith(np_):
                        typ = '1'
                    elif _norm(a).startswith(np_) and not _norm(h).startswith(np_):
                        typ = '2'
            out.append({
                'zrodlo': ZRODLO,
                'typer': typer,
                'h': h, 'a': a,
                'liga': None,
                'start': _rok(dm.group(1), data) if dm else None,
                'typ': typ,
                'typ_raw': typ_raw,
                'kurs': kurs,
                'proc': None,
                'ile_typerow': None,
                'wynik_przewidywany': None,
                'sport': sport,
                'kraj': kraj.group(1) if kraj else None,
                'bukmacher': buk,
                'rozliczenie': rozl,
                'id': pid,
            })
        except Exception:
            continue
    return out
