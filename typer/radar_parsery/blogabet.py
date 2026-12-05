"""blogabet (blogabet.com/tips, /tipsters, /) – brak typów do wyciągnięcia.

Strony z archiwum (zwykłe zapytanie i przeglądarka, bez logowania) pokazują tylko menu kategorii, listę „Top paid
services” (nazwa, yield, liczba typów) i komunikat „Please log in to view the tips.” – typy są za logowaniem.
Radar nie wybiera też blogabet do migawek (0 naszych meczów, 0 kursów). parse() zwraca więc [].
Jeżeli kiedyś w HTML pojawią się wiersze typów (blogi *.blogabet.com: <li class="feed-pick" ...>), czytamy je
ostrożnie poniżej; w przeciwnym razie [].
"""
import re
import html as _html

ZRODLO = 'blogabet'


def _txt(s):
    return re.sub(r'\s+', ' ', _html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def parse(html: str, data: str) -> list:
    out = []
    try:
        if not html or 'Please log in to view the tips' in html and 'feed-pick' not in html:
            return []
        # format blogów tipsterów (publiczne typy): <li ... class="block feed-pick ..."> ... <h3><a>Gosp - Gość</a></h3>
        # ... <div class="pick-line">Typ @ 1.85</div> ... – tylko jeśli występuje
        for blok in re.findall(r'<li[^>]*class="[^"]*feed-pick[^"]*"[^>]*>(.*?)</li>\s*(?=<li|</ul)', html, re.S):
            try:
                mecz = re.search(r'<h3[^>]*>(.*?)</h3>', blok, re.S)
                pick = re.search(r'class="pick-line"[^>]*>(.*?)</div>', blok, re.S)
                if not mecz or not pick:
                    continue
                m = _txt(mecz.group(1))
                p = _txt(pick.group(1))
                if ' - ' not in m:
                    continue
                h, a = [x.strip() for x in m.split(' - ', 1)]
                km = re.search(r'@\s*(\d+(?:\.\d+)?)', p)
                typer = re.search(r'class="feed-name"[^>]*>(.*?)<', blok, re.S)
                out.append({'zrodlo': ZRODLO, 'typer': _txt(typer.group(1)) if typer else None, 'h': h, 'a': a,
                            'liga': None, 'start': None, 'typ': None, 'typ_raw': re.sub(r'\s*@.*$', '', p),
                            'kurs': float(km.group(1)) if km else None, 'proc': None, 'ile_typerow': None,
                            'wynik_przewidywany': None})
            except Exception:
                continue
    except Exception:
        return []
    return out
