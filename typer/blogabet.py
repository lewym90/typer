"""Wersja 96 – BLOGABET z kontem właściciela (sekrety BLOGABET_LOGIN / BLOGABET_HASLO, tylko w GitHub Actions).
Krok 1 (ten plik): logowanie przeglądarką i zapis stron z typami → surowe/radar/blogabet/*.html.gz + diag.json
(do napisania czytnika na prawdziwych stronach po zalogowaniu). Hasło nigdy nie trafia do logów ani plików.
"""
import os, json, gzip, time, datetime as dt

OUT = os.path.join(os.path.dirname(__file__), '..', 'surowe', 'radar', 'blogabet')
STRONY = ['https://blogabet.com/tips', 'https://blogabet.com/tips/football']


T0 = time.time()


def main():
    os.makedirs(OUT, exist_ok=True)
    diag = dict(czas=dt.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'), kroki=[])
    login, haslo = os.environ.get('BLOGABET_LOGIN', ''), os.environ.get('BLOGABET_HASLO', '')
    diag['sekrety'] = bool(login and haslo)
    if not diag['sekrety']:
        json.dump(diag, open(os.path.join(OUT, 'diag.json'), 'w'), indent=1); print('Blogabet: brak sekretów'); return
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        try: b = pw.chromium.launch(channel='chrome', headless=True)
        except Exception: b = pw.chromium.launch(headless=True)
        ctx = b.new_context(viewport={'width': 1366, 'height': 900}, locale='en-GB',
                            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
        pg = ctx.new_page()
        def krok(n, **kw): diag['kroki'].append(dict(n=n, url=pg.url, tytul=(pg.title() if pg else ''), **kw))
        try:
            r = pg.goto('https://blogabet.com/', wait_until='domcontentloaded', timeout=60000); pg.wait_for_timeout(4000)
            krok('start', status=r.status if r else None)
            for sel in ('#onetrust-accept-btn-handler', 'button:has-text("Accept")', 'button:has-text("AGREE")'):
                try: pg.locator(sel).first.click(timeout=2000); break
                except Exception: pass
            try: pg.locator('a:has-text("LOG IN"), button:has-text("LOG IN"), a:has-text("Log in")').first.click(timeout=8000)
            except Exception as e: krok('klik_login_blad', blad=str(e)[:150])
            pg.wait_for_timeout(2500)
            pola = pg.evaluate("""() => [...document.querySelectorAll('input')].filter(i => i.offsetParent).map(i => [i.name, i.type, i.id])""")
            krok('formularz', pola=pola)
            em = pg.locator('input[type=email]:visible, input[name*=email i]:visible, input[name*=user i]:visible, input[name*=login i]:visible').first
            pw_ = pg.locator('input[type=password]:visible').first
            em.fill(login, timeout=8000); pw_.fill(haslo, timeout=8000); pw_.press('Enter')
            pg.wait_for_timeout(6000)
            tekst = pg.evaluate('() => document.body.innerText')
            diag['zalogowany'] = ('LOG IN' not in tekst[:3000]) or ('Logout' in tekst) or ('LOG OUT' in tekst.upper())
            krok('po_logowaniu', zalogowany=diag['zalogowany'], fragment=tekst[:300])
            if 'editprofile' in pg.url:      # nowe konto: Blogabet wymaga uzupełnienia profilu (kraj) – inaczej każda strona tu wraca
                pola = pg.evaluate("""() => [...document.querySelectorAll('input,select,textarea,button')].filter(i => i.offsetParent).map(i => [i.tagName, i.name, i.type, i.id, (i.innerText||i.value||'').slice(0,30)])""")
                ustaw = pg.evaluate("""() => {
                    const wyb = (name, f) => { const s = document.querySelector('select[name=' + name + ']'); if (!s) return name + ':brak';
                        const o = [...s.options].find(f); if (!o) return name + ':brak opcji'; s.value = o.value;
                        s.dispatchEvent(new Event('change', {bubbles: true}));
                        if (window.jQuery && jQuery(s).selectpicker) try { jQuery(s).selectpicker('refresh'); } catch (e) {}
                        return name + ':' + o.text; };
                    return [wyb('country_id', o => o.text.trim() === 'Poland'), wyb('language_id', o => o.text.trim() === 'English'),
                            wyb('timezone', o => o.text.includes('Warsaw')), wyb('oddstyle_id', o => o.text.includes('Decimal'))]; }""")
                try: pg.locator('button[name=edit]').first.click(timeout=6000)
                except Exception as e: krok('zapis_blad', blad=str(e)[:150])
                diag['profil_ustawienia'] = ustaw
                pg.wait_for_timeout(5000)
                krok('profil', pola=pola[:40], po=pg.evaluate('() => document.body.innerText')[:400])
            lista = list(STRONY)
            for i, u in enumerate(lista):
                if i >= 2 and time.time() - T0 > 6 * 60: break
                r = pg.goto(u, wait_until='domcontentloaded', timeout=60000); pg.wait_for_timeout(5000)
                xhr = []
                pg.on('request', lambda rq: xhr.append(rq.url[:160]) if rq.resource_type in ('xhr', 'fetch') and 'blogabet' in rq.url else None)
                for _ in range(25 if i < 2 else 0):                 # przewijanie do końca – kanał doładowuje kolejne typy
                    n0 = pg.locator('li._feedPick').count()
                    pg.evaluate('() => window.scrollTo(0, document.body.scrollHeight)'); pg.keyboard.press('End'); pg.wait_for_timeout(1800)
                    for sel in ('a:has-text("Load more")', 'button:has-text("Load more")', 'a:has-text("Show more")', '#_loadMore'):
                        try:
                            if pg.locator(sel).first.is_visible(): pg.locator(sel).first.click(timeout=2000); pg.wait_for_timeout(1500)
                        except Exception: pass
                    if pg.locator('li._feedPick').count() == n0 and _ > 3: break
                diag.setdefault('xhr', {})[u] = list(dict.fromkeys(xhr))[:15]
                html = pg.content(); t = pg.evaluate('() => document.body.innerText')
                if u.endswith('/tips/football'):     # wersja 96: ligi z największą liczbą typów – każda strona pokazuje 20 najnowszych
                    import re as _re
                    ligi = sorted({(int(n), lid) for lid, n in _re.findall(r'href="https://blogabet.com/tips/football/(\d+)"[^>]*>.*?</i>\s*[^<]*?<span[^>]*>\s*(\d+)', html, _re.S)
                                   if lid not in ('338', '524')}, reverse=True)
                    if not ligi:
                        ligi = sorted({(int(n), lid) for lid, n in _re.findall(r'football/(\d+)"[^>]*>(?:(?!</a>).)*?(\d+)\s*</', html, _re.S) if lid not in ('338', '524')}, reverse=True)
                    lista += [f'https://blogabet.com/tips/football/{lid}' for n, lid in ligi[:40]]
                    diag['ligi'] = len(ligi)
                for x in (haslo, login, login.split('@')[0]):
                    if x and len(x) > 3: html = html.replace(x, '***'); t = t.replace(x, '***')
                if i < 2: gzip.open(os.path.join(OUT, f'strona_{i}.html.gz'), 'wb').write(html.encode())
                krok(f'strona_{i}', status=r.status if r else None, dlugosc=len(html), zaloguj_sie='log in to view' in t.lower(), fragment=t[:400])
                try:
                    import sys; sys.path.insert(0, os.path.dirname(__file__))
                    import pandas as pd, radar_parsery.blogabet as P
                    dzien = dt.datetime.now().strftime('%Y-%m-%d')
                    nowe = pd.DataFrame(P.parse(html, dzien))
                    if len(nowe):
                        nowe['dzien'] = dzien; nowe['migawka'] = dt.datetime.utcnow().strftime('%H%M')
                        kat = os.path.join(os.path.dirname(__file__), '..', 'docs', 'data', 'archiwum', 'radar_typy_blogabet'); os.makedirs(kat, exist_ok=True)
                        f = os.path.join(kat, f'{dzien}.csv.gz')
                        try: stare = pd.read_csv(f, dtype=str)
                        except Exception: stare = pd.DataFrame()
                        wsz = pd.concat([stare, nowe.astype(str)], ignore_index=True).drop_duplicates('id', keep='first')
                        wsz.to_csv(f, index=False, compression='gzip'); diag.setdefault('typow', {})[u] = int(len(nowe)); diag['typow_dzien'] = int(len(wsz))
                except Exception as e: krok('zapis_typow_blad', blad=str(e)[:200])
        except Exception as e: krok('blad', blad=f'{type(e).__name__}: {e}'[:300])
        b.close()
    s = json.dumps(diag, ensure_ascii=False, indent=1)
    for x in (haslo, login, login.split('@')[0]):
        if x and len(x) > 3: s = s.replace(x, '***')
    open(os.path.join(OUT, 'diag.json'), 'w').write(s)
    print('Blogabet:', 'zalogowany' if diag.get('zalogowany') else 'NIE zalogowany', [k['n'] for k in diag['kroki']])


if __name__ == '__main__':
    main()
