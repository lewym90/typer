// Goniec – bot WhatsApp właściciela na serwerze. Każda aplikacja ma swój KANAŁ = osobną grupę WhatsApp (Ty + bot, możesz
// dodać inne osoby). Aplikacje wysyłają powiadomienia: POST /wyslij z kluczem kanału. Wiadomości napisane w grupie mogą
// (opcjonalnie) trafiać do aplikacji (webhook) – pod przyszłe rozmowy z botem.
//
// Porty: publiczny (przez Caddy /goniec-api) – tylko /wyslij i /zdrowie; administracyjny – tylko 127.0.0.1, używa go
// polecenie `goniec` na serwerze. Dane: /var/lib/goniec (sesja WhatsApp, kanały, kolejka). Nic tajnego w repozytorium.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

export const WERSJA = '1.0.0';
const DANE = process.env.GONIEC_DANE || '/var/lib/goniec';
const PORT = +(process.env.GONIEC_PORT || 18930);
const PORT_ADMIN = +(process.env.GONIEC_PORT_ADMIN || 18931);
const LIMIT_NA_MINUTE = 30;          // wiadomości na kanał na minutę
const KOLEJKA_MAX = 500, KOLEJKA_H = 48;

// ------------------------------------------------------------------ stan (kanały, właściciel, kolejka)
export function nowyStan(katalog = DANE) {
  const plik = path.join(katalog, 'stan.json');
  let s = { wlasciciel: null, kanaly: {}, kolejka: [] };
  try { s = { ...s, ...JSON.parse(fs.readFileSync(plik, 'utf8')) }; } catch {}
  const zapisz = () => { const t = plik + '.tmp'; fs.writeFileSync(t, JSON.stringify(s, null, 1), { mode: 0o600 }); fs.renameSync(t, plik); };
  return { s, zapisz };
}

export const hasz = k => crypto.createHash('sha256').update(String(k)).digest('hex');
export const nowyKlucz = () => 'gon_' + crypto.randomBytes(24).toString('base64url');
export const numer = n => String(n || '').replace(/\D/g, '');
const jidOsoby = n => `${numer(n)}@s.whatsapp.net`;
const ID_KANALU = /^[a-z0-9][a-z0-9_-]{1,30}$/;

function rowne(a, b) {
  const x = Buffer.from(String(a)), y = Buffer.from(String(b));
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

// ------------------------------------------------------------------ logika (bez sieci – łatwa do testów)
export function utworzGonca({ stan, wa, log = console }) {
  const { s, zapisz } = stan;
  const licznik = new Map();

  function kanalPoKluczu(klucz) {
    const h = hasz(klucz);
    for (const [id, k] of Object.entries(s.kanaly)) if (k.klucz && rowne(k.klucz, h)) return id;
    return null;
  }

  async function grupa(id) {
    const k = s.kanaly[id];
    if (k.jid) return k.jid;
    if (!s.wlasciciel) throw new Error('Brak właściciela – uruchom: goniec wlasciciel <twój numer>');
    const g = await wa.utworzGrupe(k.nazwa, [jidOsoby(s.wlasciciel)]);
    k.jid = g; zapisz();
    try { await wa.uczestnicy(g, [jidOsoby(s.wlasciciel)], 'promote'); } catch (e) { log.warn?.('nadanie admina:', e.message); }
    try { await wa.opis(g, `Powiadomienia: ${k.nazwa}. Grupa prowadzona przez Gońca.`); } catch {}
    return g;
  }

  async function wyslijDoKanalu(id, tekst) {
    if (!wa.polaczony()) {
      s.kolejka.push({ id, tekst, czas: Date.now() });
      if (s.kolejka.length > KOLEJKA_MAX) s.kolejka.splice(0, s.kolejka.length - KOLEJKA_MAX);
      zapisz(); return { ok: true, kolejka: true };
    }
    const jid = await grupa(id);
    await wa.wyslij(jid, tekst);
    s.kanaly[id].wyslane = (s.kanaly[id].wyslane || 0) + 1; s.kanaly[id].ostatnio = new Date().toISOString(); zapisz();
    return { ok: true };
  }

  async function oprozniKolejke() {
    const teraz = Date.now(), stare = s.kolejka; s.kolejka = []; zapisz();
    for (const w of stare) {
      if (teraz - w.czas > KOLEJKA_H * 3600e3 || !s.kanaly[w.id]) continue;
      try { await wyslijDoKanalu(w.id, w.tekst); } catch (e) { log.warn?.('kolejka:', e.message); s.kolejka.push(w); }
    }
    zapisz();
  }

  function limit(id) {
    const m = Math.floor(Date.now() / 60000), k = `${id}:${m}`;
    const n = (licznik.get(k) || 0) + 1; licznik.set(k, n);
    if (licznik.size > 1000) licznik.clear();
    return n <= LIMIT_NA_MINUTE;
  }

  // wiadomość napisana w grupie kanału → webhook aplikacji (jeśli ustawiony); odpowiedź aplikacji wraca do grupy
  async function przychodzaca(jidGrupy, od, tekst) {
    const id = Object.keys(s.kanaly).find(i => s.kanaly[i].jid === jidGrupy);
    if (!id || !s.kanaly[id].webhook || !tekst) return;
    const cialo = JSON.stringify({ kanal: id, od: numer(od), tekst, czas: new Date().toISOString() });
    const podpis = crypto.createHmac('sha256', s.kanaly[id].webhook_sekret || '').update(cialo).digest('hex');
    try {
      const r = await fetch(s.kanaly[id].webhook, { method: 'POST', body: cialo, signal: AbortSignal.timeout(20000),
        headers: { 'content-type': 'application/json', 'x-goniec-podpis': podpis } });
      const j = await r.json().catch(() => null);
      if (j && typeof j.odpowiedz === 'string' && j.odpowiedz.trim()) await wa.wyslij(jidGrupy, j.odpowiedz.slice(0, 4000));
    } catch (e) { log.warn?.('webhook', id, e.message); }
  }

  // ---------------- polecenia administracyjne
  const admin = {
    stan: () => ({ wersja: WERSJA, polaczony: wa.polaczony(), zarejestrowany: wa.zarejestrowany(), wlasciciel: s.wlasciciel,
      kolejka: s.kolejka.length,
      kanaly: Object.fromEntries(Object.entries(s.kanaly).map(([i, k]) => [i, { nazwa: k.nazwa, grupa: !!k.jid, wyslane: k.wyslane || 0,
        ostatnio: k.ostatnio || null, webhook: !!k.webhook }])) }),
    paruj: async ({ numer: n }) => {
      if (wa.zarejestrowany()) return { ok: false, blad: 'Bot jest już połączony z WhatsAppem. Aby połączyć inny numer: goniec wyloguj' };
      if (numer(n).length < 9) return { ok: false, blad: 'Podaj numer BOTA z kierunkowym, np. 48600100200' };
      return { ok: true, kod: await wa.kodParowania(numer(n)) };
    },
    wlasciciel: ({ numer: n }) => {
      if (numer(n).length < 9) return { ok: false, blad: 'Podaj SWÓJ numer z kierunkowym, np. 48600100200' };
      s.wlasciciel = numer(n); zapisz(); return { ok: true, wlasciciel: s.wlasciciel };
    },
    kanal: ({ id, nazwa }) => {
      if (!ID_KANALU.test(id || '')) return { ok: false, blad: 'Nazwa kanału: małe litery, cyfry, - lub _ (np. typer, smart-home)' };
      if (s.kanaly[id]) return { ok: false, blad: `Kanał ${id} już istnieje (nowy klucz: goniec klucz ${id})` };
      const klucz = nowyKlucz();
      s.kanaly[id] = { nazwa: (nazwa || id).slice(0, 60), klucz: hasz(klucz), utworzono: new Date().toISOString() }; zapisz();
      return { ok: true, id, klucz };
    },
    klucz: ({ id }) => {
      if (!s.kanaly[id]) return { ok: false, blad: `Nie ma kanału ${id}` };
      const klucz = nowyKlucz(); s.kanaly[id].klucz = hasz(klucz); zapisz(); return { ok: true, id, klucz };
    },
    usun_kanal: ({ id }) => {
      if (!s.kanaly[id]) return { ok: false, blad: `Nie ma kanału ${id}` };
      delete s.kanaly[id]; zapisz(); return { ok: true, uwaga: 'Grupa w WhatsAppie zostaje – możesz ją usunąć w telefonie.' };
    },
    osoba: async ({ id, numer: n, akcja }) => {
      if (!s.kanaly[id]) return { ok: false, blad: `Nie ma kanału ${id}` };
      if (numer(n).length < 9) return { ok: false, blad: 'Podaj numer z kierunkowym' };
      const jid = await grupa(id);
      await wa.uczestnicy(jid, [jidOsoby(n)], akcja === 'usun' ? 'remove' : 'add');
      return { ok: true };
    },
    zaproszenie: async ({ id }) => {
      if (!s.kanaly[id]) return { ok: false, blad: `Nie ma kanału ${id}` };
      return { ok: true, link: 'https://chat.whatsapp.com/' + await wa.zaproszenie(await grupa(id)) };
    },
    webhook: ({ id, adres }) => {
      if (!s.kanaly[id]) return { ok: false, blad: `Nie ma kanału ${id}` };
      if (adres && !/^https:\/\//.test(adres)) return { ok: false, blad: 'Adres webhooka musi zaczynać się od https://' };
      s.kanaly[id].webhook = adres || null;
      s.kanaly[id].webhook_sekret = adres ? crypto.randomBytes(24).toString('base64url') : null; zapisz();
      return { ok: true, sekret: s.kanaly[id].webhook_sekret };
    },
    test: async ({ id, tekst }) => {
      if (!s.kanaly[id]) return { ok: false, blad: `Nie ma kanału ${id}` };
      return wyslijDoKanalu(id, tekst || `Test Gońca – kanał ${s.kanaly[id].nazwa} działa.`);
    },
    wyloguj: async () => { await wa.wyloguj(); return { ok: true }; },
  };

  return { kanalPoKluczu, wyslijDoKanalu, oprozniKolejke, limit, przychodzaca, admin };
}

// ------------------------------------------------------------------ HTTP
const czytaj = req => new Promise((ok, zle) => {
  let d = ''; req.setEncoding('utf8');
  req.on('data', c => { d += c; if (d.length > 64e3) { zle(new Error('za duże')); req.destroy(); } });
  req.on('end', () => { try { ok(d ? JSON.parse(d) : {}); } catch { zle(new Error('zły JSON')); } });
});
const odp = (res, kod, obj) => { res.writeHead(kod, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }); res.end(JSON.stringify(obj)); };

export function serwerPubliczny(g, wa) {
  return http.createServer(async (req, res) => {
    const u = new URL(req.url, 'http://x'); const p = u.pathname.replace(/^\/goniec-api/, '') || '/';
    try {
      if (req.method === 'GET' && p === '/zdrowie') return odp(res, 200, { ok: true, wersja: WERSJA, polaczony: wa.polaczony() });
      if (req.method === 'POST' && p === '/wyslij') {
        const auth = String(req.headers.authorization || '').replace(/^Bearer\s+/i, '');
        const id = auth && g.kanalPoKluczu(auth);
        if (!id) return odp(res, 401, { ok: false, blad: 'Zły klucz' });
        const b = await czytaj(req);
        if (b.kanal && b.kanal !== id) return odp(res, 403, { ok: false, blad: 'Klucz należy do innego kanału' });
        const tekst = String(b.tekst || '').trim();
        if (!tekst) return odp(res, 400, { ok: false, blad: 'Brak tekstu' });
        if (!g.limit(id)) return odp(res, 429, { ok: false, blad: 'Za dużo wiadomości na minutę' });
        return odp(res, 200, await g.wyslijDoKanalu(id, tekst.slice(0, 4000)));
      }
      odp(res, 404, { ok: false, blad: 'Nie ma takiej ścieżki' });
    } catch (e) { odp(res, 500, { ok: false, blad: e.message }); }
  });
}

export function serwerAdmin(g, kluczAdmina) {
  return http.createServer(async (req, res) => {
    try {
      if (!rowne(String(req.headers['x-admin'] || ''), kluczAdmina)) return odp(res, 401, { ok: false, blad: 'Zły klucz administratora' });
      const polecenie = new URL(req.url, 'http://x').pathname.replace(/^\/+/, '');
      if (!g.admin[polecenie]) return odp(res, 404, { ok: false, blad: 'Nieznane polecenie' });
      odp(res, 200, await g.admin[polecenie](req.method === 'POST' ? await czytaj(req) : {}));
    } catch (e) { odp(res, 500, { ok: false, blad: e.message }); }
  });
}

// ------------------------------------------------------------------ WhatsApp (Baileys)
async function polaczenieWhatsApp(log, naWiadomosc, naPolaczenie) {
  const B = await import('baileys');
  const pino = (await import('pino')).default;
  const L = pino({ level: process.env.GONIEC_LOG || 'warn' });
  const KAT = path.join(DANE, 'sesja');
  let sock = null, otwarte = false, gotowyDoParowania = null, stop = false;

  async function start() {
    const { state, saveCreds } = await B.useMultiFileAuthState(KAT);
    const { version } = await B.fetchLatestBaileysVersion().catch(() => ({ version: undefined }));
    sock = B.makeWASocket({ version, auth: { creds: state.creds, keys: B.makeCacheableSignalKeyStore(state.keys, L) }, logger: L,
      browser: B.Browsers.ubuntu('Goniec'), markOnlineOnConnect: false, syncFullHistory: false, printQRInTerminal: false });
    sock.ev.on('creds.update', saveCreds);
    sock.ev.on('connection.update', u => {
      if (u.qr && !gotowyDoParowania) gotowyDoParowania = Date.now();
      if (u.connection === 'open') { otwarte = true; log.log('WhatsApp: połączono'); naPolaczenie(); }
      if (u.connection === 'close') {
        otwarte = false;
        const kod = u.lastDisconnect?.error?.output?.statusCode;
        if (kod === B.DisconnectReason.loggedOut) { log.log('WhatsApp: wylogowano – potrzebne ponowne parowanie (goniec paruj)'); fs.rmSync(KAT, { recursive: true, force: true }); }
        if (!stop) setTimeout(start, kod === B.DisconnectReason.loggedOut ? 2000 : 5000);
      }
    });
    sock.ev.on('messages.upsert', ({ messages, type }) => {
      if (type !== 'notify') return;
      for (const m of messages) {
        if (m.key.fromMe || !B.isJidGroup(m.key.remoteJid)) continue;
        const t = m.message?.conversation || m.message?.extendedTextMessage?.text;
        if (t) naWiadomosc(m.key.remoteJid, m.key.participant || '', t).catch(() => {});
      }
    });
  }
  await start();
  return {
    polaczony: () => otwarte,
    zarejestrowany: () => !!sock?.authState?.creds?.registered,
    kodParowania: async n => {
      for (let i = 0; i < 40 && !gotowyDoParowania; i++) await new Promise(r => setTimeout(r, 500));
      const k = await sock.requestPairingCode(n); return k.match(/.{1,4}/g).join('-');
    },
    utworzGrupe: async (nazwa, osoby) => (await sock.groupCreate(nazwa, osoby)).id,
    uczestnicy: (jid, osoby, akcja) => sock.groupParticipantsUpdate(jid, osoby, akcja),
    opis: (jid, t) => sock.groupUpdateDescription(jid, t),
    zaproszenie: jid => sock.groupInviteCode(jid),
    wyslij: (jid, tekst) => sock.sendMessage(jid, { text: tekst }),
    wyloguj: async () => { try { await sock.logout(); } catch {} fs.rmSync(KAT, { recursive: true, force: true }); },
  };
}

// ------------------------------------------------------------------ start usługi
if (import.meta.url === `file://${process.argv[1]}`) {
  fs.mkdirSync(DANE, { recursive: true, mode: 0o700 });
  const plikAdmina = path.join(DANE, 'admin.key');
  if (!fs.existsSync(plikAdmina)) fs.writeFileSync(plikAdmina, crypto.randomBytes(24).toString('base64url'), { mode: 0o600 });
  const kluczAdmina = fs.readFileSync(plikAdmina, 'utf8').trim();
  const stan = nowyStan();
  let g = null;
  const wa = await polaczenieWhatsApp(console, (jid, od, t) => g.przychodzaca(jid, od, t), () => g?.oprozniKolejke().catch(() => {}));
  g = utworzGonca({ stan, wa });
  serwerPubliczny(g, wa).listen(PORT, '127.0.0.1', () => console.log(`Goniec ${WERSJA}: publiczny 127.0.0.1:${PORT}`));
  serwerAdmin(g, kluczAdmina).listen(PORT_ADMIN, '127.0.0.1', () => console.log(`Goniec: administracja 127.0.0.1:${PORT_ADMIN}`));
}
