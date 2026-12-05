"""tipsto (tipsto.io) – brak typów.

Strona główna jest blokowana (radar: blokada=True), /tips → 404. Zapisane przykłady to artykuły bloga Wix
(„Demystifying Sports Tipsters”, „Football Bet Types”) – bez typów. Radar nie wybiera tipsto do migawek.
parse() zwraca [].
"""

ZRODLO = 'tipsto'


def parse(html: str, data: str) -> list:
    return []
