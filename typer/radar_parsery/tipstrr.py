"""tipstrr (tipstrr.com/tips, /tipsters, /free-tips) – brak typów w zapisanych stronach.

Zwykłe zapytanie z polskiego serwera → 403 (Cloudflare). Przeglądarka dostaje stronę-skorupę Angulara
„Error | 404 | Tipstrr” (stan w <script id="tipstrr-state"> zawiera tylko stopkę/wyspy HTML, bez typów).
Do migawek radar wybrał… plik JS (tipstrr-frontend-main-*.main.*.js, bo zawiera dużo liczb) – to kod, nie dane.
parse() rozpoznaje te przypadki i zwraca [].
"""
import re

ZRODLO = 'tipstrr'


def parse(html: str, data: str) -> list:
    try:
        if not html:
            return []
        poczatek = html.lstrip()[:200]
        if poczatek.startswith(('"use strict"', '(self.webpackChunk', 'var ', '!function')) or 'webpackChunktipstrr' in poczatek:
            return []  # paczka JS
        if re.search(r'<title>\s*Error \| 404', html):
            return []
        # brak znanego formatu z typami
        return []
    except Exception:
        return []
