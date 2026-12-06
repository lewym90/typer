// Testy Gońca bez prawdziwego WhatsAppa: node --test goniec/test/
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import { nowyStan, utworzGonca, serwerPubliczny, serwerAdmin, hasz } from '../serwer/goniec.mjs';

function sztucznyWA() {
  const w = { pol: true, wyslane: [], grupy: [], uczest: [] };
  return Object.assign(w, {
    polaczony: () => w.pol, zarejestrowany: () => true, kodParowania: async () => 'ABCD-EFGH',
    utworzGrupe: async (n, o) => { w.grupy.push([n, o]); return `${w.grupy.length}@g.us`; },
    uczestnicy: async (j, o, a) => { w.uczest.push([j, o, a]); }, opis: async () => {}, zaproszenie: async () => 'KOD123',
    wyslij: async (j, t) => { w.wyslane.push([j, t]); }, wyloguj: async () => {},
  });
}
function przygotuj() {
  const kat = fs.mkdtempSync(path.join(os.tmpdir(), 'goniec-'));
  const stan = nowyStan(kat), wa = sztucznyWA();
  return { kat, stan, wa, g: utworzGonca({ stan, wa, log: { warn() {}, log() {} } }) };
}
const zadanie = (port, metoda, sciezka, cialo, naglowki = {}) => new Promise((ok, zle) => {
  const r = http.request({ host: '127.0.0.1', port, method: metoda, path: sciezka, headers: { 'content-type': 'application/json', ...naglowki } }, res => {
    let d = ''; res.on('data', c => d += c); res.on('end', () => ok({ kod: res.statusCode, j: JSON.parse(d) }));
  });
  r.on('error', zle); if (cialo) r.write(JSON.stringify(cialo)); r.end();
});
const nasluch = srv => new Promise(ok => srv.listen(0, '127.0.0.1', () => { srv.unref(); ok(srv.address().port); }));

test('kanał: klucz pokazany raz, zapisany jako skrót; grupa zakładana przy pierwszej wiadomości', async () => {
  const { stan, wa, g } = przygotuj();
  assert.equal((await g.admin.wlasciciel({ numer: '+48 600 100 200' })).wlasciciel, '48600100200');
  const k = await g.admin.kanal({ id: 'typer', nazwa: 'Typer' });
  assert.ok(k.ok && k.klucz.startsWith('gon_'));
  assert.equal(stan.s.kanaly.typer.klucz, hasz(k.klucz));
  assert.ok(!JSON.stringify(stan.s).includes(k.klucz));
  assert.equal(g.kanalPoKluczu(k.klucz), 'typer');
  assert.equal(g.kanalPoKluczu('zly'), null);
  await g.wyslijDoKanalu('typer', 'cześć');
  assert.deepEqual(wa.grupy, [['Typer', ['48600100200@s.whatsapp.net']]]);
  assert.deepEqual(wa.uczest[0], ['1@g.us', ['48600100200@s.whatsapp.net'], 'promote']);
  await g.wyslijDoKanalu('typer', 'drugi');
  assert.equal(wa.grupy.length, 1);                      // ta sama grupa
  assert.deepEqual(wa.wyslane.map(x => x[1]), ['cześć', 'drugi']);
});

test('każdy kanał to osobna grupa; zła nazwa i duplikat odrzucone', async () => {
  const { wa, g } = przygotuj();
  g.admin.wlasciciel({ numer: '48600100200' });
  g.admin.kanal({ id: 'typer' }); g.admin.kanal({ id: 'smart-home', nazwa: 'Smart Home' });
  assert.equal(g.admin.kanal({ id: 'typer' }).ok, false);
  assert.equal(g.admin.kanal({ id: 'Zła Nazwa' }).ok, false);
  await g.wyslijDoKanalu('typer', 'a'); await g.wyslijDoKanalu('smart-home', 'b');
  assert.deepEqual(wa.wyslane, [['1@g.us', 'a'], ['2@g.us', 'b']]);
});

test('bez połączenia wiadomości czekają w kolejce i wychodzą po połączeniu', async () => {
  const { wa, g, stan } = przygotuj();
  g.admin.wlasciciel({ numer: '48600100200' }); g.admin.kanal({ id: 'typer' });
  wa.pol = false;
  assert.deepEqual(await g.wyslijDoKanalu('typer', 'później'), { ok: true, kolejka: true });
  assert.equal(stan.s.kolejka.length, 1);
  wa.pol = true; await g.oprozniKolejke();
  assert.equal(stan.s.kolejka.length, 0); assert.deepEqual(wa.wyslane.map(x => x[1]), ['później']);
});

test('nowy klucz unieważnia stary; dodanie osoby i link zaproszenia', async () => {
  const { wa, g } = przygotuj();
  g.admin.wlasciciel({ numer: '48600100200' });
  const k1 = g.admin.kanal({ id: 'typer' }).klucz, k2 = g.admin.klucz({ id: 'typer' }).klucz;
  assert.equal(g.kanalPoKluczu(k1), null); assert.equal(g.kanalPoKluczu(k2), 'typer');
  assert.ok((await g.admin.osoba({ id: 'typer', numer: '48500400300', akcja: 'dodaj' })).ok);
  assert.deepEqual(wa.uczest.at(-1), ['1@g.us', ['48500400300@s.whatsapp.net'], 'add']);
  assert.equal((await g.admin.zaproszenie({ id: 'typer' })).link, 'https://chat.whatsapp.com/KOD123');
});

test('HTTP: /wyslij wymaga klucza, pilnuje kanału i limitu; /goniec-api/ też działa', async () => {
  const { g, wa } = przygotuj();
  g.admin.wlasciciel({ numer: '48600100200' });
  const k = g.admin.kanal({ id: 'typer' }).klucz, k2 = g.admin.kanal({ id: 'inny' }).klucz;
  const port = await nasluch(serwerPubliczny(g, wa));
  assert.equal((await zadanie(port, 'POST', '/wyslij', { tekst: 'x' })).kod, 401);
  assert.equal((await zadanie(port, 'POST', '/wyslij', { tekst: 'x', kanal: 'typer' }, { authorization: `Bearer ${k2}` })).kod, 403);
  assert.equal((await zadanie(port, 'POST', '/wyslij', { tekst: '  ' }, { authorization: `Bearer ${k}` })).kod, 400);
  const r = await zadanie(port, 'POST', '/goniec-api/wyslij', { tekst: 'Typy dnia' }, { authorization: `Bearer ${k}` });
  assert.deepEqual([r.kod, r.j.ok], [200, true]);
  assert.equal((await zadanie(port, 'GET', '/goniec-api/zdrowie')).j.ok, true);
  let ost; for (let i = 0; i < 31; i++) ost = await zadanie(port, 'POST', '/wyslij', { tekst: 'spam' }, { authorization: `Bearer ${k}` });
  assert.equal(ost.kod, 429);
  // administracja nie jest dostępna przez port publiczny
  assert.equal((await zadanie(port, 'POST', '/kanal', { id: 'zly' })).kod, 404);
});

test('HTTP admin: tylko z kluczem administratora', async () => {
  const { g } = przygotuj();
  const port = await nasluch(serwerAdmin(g, 'tajny'));
  assert.equal((await zadanie(port, 'POST', '/stan', {})).kod, 401);
  const r = await zadanie(port, 'POST', '/kanal', { id: 'typer', nazwa: 'Typer' }, { 'x-admin': 'tajny' });
  assert.ok(r.j.ok && r.j.klucz);
  assert.equal((await zadanie(port, 'POST', '/paruj', { numer: '48600100200' }, { 'x-admin': 'tajny' })).j.ok, false); // już zarejestrowany
});

test('wiadomość w grupie → webhook aplikacji → odpowiedź wraca do grupy', async () => {
  const { g, wa } = przygotuj();
  g.admin.wlasciciel({ numer: '48600100200' }); g.admin.kanal({ id: 'typer' });
  await g.wyslijDoKanalu('typer', 'start');
  const odebrane = [];
  const app = http.createServer((req, res) => { let d = ''; req.on('data', c => d += c); req.on('end', () => {
    odebrane.push([JSON.parse(d), req.headers['x-goniec-podpis']]); res.end(JSON.stringify({ odpowiedz: 'Dziś 3 typy' })); }); });
  const p = await nasluch(app);
  const w = g.admin.webhook({ id: 'typer', adres: 'https://x' });
  assert.ok(w.ok && w.sekret);
  const stary = globalThis.fetch;
  globalThis.fetch = (u, o) => stary(`http://127.0.0.1:${p}/`, o);
  try { await g.przychodzaca('1@g.us', '48600100200@s.whatsapp.net', 'co dziś?'); } finally { globalThis.fetch = stary; }
  assert.equal(odebrane[0][0].tekst, 'co dziś?'); assert.equal(odebrane[0][0].kanal, 'typer'); assert.ok(odebrane[0][1]);
  assert.deepEqual(wa.wyslane.at(-1), ['1@g.us', 'Dziś 3 typy']);
  assert.equal(g.admin.webhook({ id: 'typer', adres: 'http://niebezpieczny' }).ok, false);
});
