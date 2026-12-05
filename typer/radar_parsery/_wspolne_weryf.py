"""Wspólne narzędzia czytników platform typerskich (olbg, bettingexpert, betrush, oddsportal, ...)."""
import re


def _norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def typ_z_tekstu(txt, h, a):
    """Normalizacja opisu typu (angielski) do 1/X/2/1X/X2/12/Over/Under/BTTS; None dla innych rynków."""
    t = (txt or '').strip()
    lo = t.lower()
    if not t:
        return None
    if re.search(r'half|1st|2nd|corner|card|booking|handicap|\(ah\)|\(eh\)|\bah\b|draw no bet|\bdnb\b|scorer|shots|player|'
                 r'quarter|period|\bsets?\b|\bgames?\b|points|asian|&|\+|\bmaps?\b|\band\b|\bwin to nil\b|clean sheet|'
                 r'team total|exact|correct score|\bodd\b|\beven\b|\bht\b|\bft\b.*\bht\b', lo):
        return None
    if re.search(r'[-+]\s*\d', lo):  # handicap / wynik dokładny (np. "Juventus-1.5", "2-0")
        return None
    m = re.search(r'\b(over|under)\s*\(?\s*(\d+(?:[.,]\d+)?)', lo)
    if m:
        if re.search(r'team total|\b(home|away)\b team', lo):
            return None
        ln = float(m.group(2).replace(',', '.'))
        if ln in (1.5, 2.5, 3.5) and ('goal' in lo or not re.search(r'point|corner|card|game', lo)):
            return f'{m.group(1).capitalize()} {ln:.1f}'
        return None
    if re.search(r'both teams to score|\bbtt?s\b|\bgg\b|both to score', lo):
        if re.search(r'\bno\b|\bnot\b', lo):
            return 'BTTS Nie'
        return 'BTTS Tak'
    nh, na, nt = _norm(h), _norm(a), _norm(t)
    if re.fullmatch(r'(1x|x2|12)', lo.replace(' ', '')):
        return lo.replace(' ', '').upper()
    if re.fullmatch(r'[12x]', lo):
        return lo.upper()
    if 'double chance' in lo or ' or draw' in lo or 'draw or ' in lo or re.search(r'\bor\b', lo):
        has_h = nh and nh in nt
        has_a = na and na in nt
        has_d = 'draw' in lo
        if has_h and has_a:
            return '12'
        if has_h and has_d:
            return '1X'
        if has_a and has_d:
            return 'X2'
        return None
    if lo in ('draw', 'the draw', 'x', 'draw (x)') or re.fullmatch(r'(match result:?\s*)?draw', lo):
        return 'X'
    w = re.sub(r'\s+(to win|win|wins|to beat.*|ml|moneyline|\(ml\)|to win the match|- match result)\s*$', '', lo)
    w = re.sub(r'^(match result:?|1x2:?|full time result:?)\s*', '', w)
    nw = _norm(w)
    if lo in ('home', 'home win', '1 (home)') or nw == 'home' or nw == 'homewin':
        return '1'
    if lo in ('away', 'away win') or nw in ('away', 'awaywin'):
        return '2'
    if not nw:
        return None
    if nw == nh and nw != na:
        return '1'
    if nw == na and nw != nh:
        return '2'
    m1 = len(nh or "") >= 3 and len(nw) >= 4 and (nw in nh or nh in nw)
    m2 = len(na or "") >= 3 and len(nw) >= 4 and (nw in na or na in nw)
    if m1 and not m2:
        return '1'
    if m2 and not m1:
        return '2'
    return None
