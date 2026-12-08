#!/usr/bin/env python3
"""Lädt alle Paketautomaten, Paketshops und Postfilialen in Deutschland aus OpenStreetMap (Overpass)
und legt sie als kleine Kacheln (0,5° x 0,5°) unter paketstationen/data/ ab.
Die App lädt dann nur die Kacheln rund um den Standort vom eigenen Server – schnell und unabhängig davon,
ob die öffentlichen Overpass-Server gerade überlastet sind.
Aufruf im Repo-Hauptordner: python .github/scripts/paketstationen_data.py
Schreibt nur, wenn sich die Daten geändert haben. Bricht ohne Änderung ab, wenn ein Bundesland nicht geladen werden kann."""
import json, os, re, sys, time, math, shutil, datetime, urllib.request, urllib.parse

ROOT = os.getcwd()
OUT = os.path.join(ROOT, 'paketstationen', 'data')
STATES = ['DE-BB', 'DE-BE', 'DE-BW', 'DE-BY', 'DE-HB', 'DE-HE', 'DE-HH', 'DE-MV',
          'DE-NI', 'DE-NW', 'DE-RP', 'DE-SH', 'DE-SL', 'DE-SN', 'DE-ST', 'DE-TH']
SERVERS = ['https://overpass-api.de/api/interpreter',
           'https://overpass.private.coffee/api/interpreter',
           'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
           'https://overpass.kumi.systems/api/interpreter']
UA = 'Toolbox-Paketstationen/1.0 (+https://github.com/ricogrutze-oss/tool)'

CARRIERS = [('DHL', r'\b(dhl|deutsche post|packstation|poststation|postfiliale|paketbox)\b'),
            ('Hermes', r'hermes'), ('DPD', r'\bdpd\b|pickup'), ('UPS', r'\bups\b'),
            ('GLS', r'\bgls\b'), ('Amazon', r'amazon')]


def query(state):
    q = (f'[out:json][timeout:600];area["ISO3166-2"="{state}"][admin_level=4]->.a;'
         '(nwr["amenity"="parcel_locker"](area.a);nwr["amenity"="post_office"](area.a);nwr["post_office"](area.a););'
         'out center tags;')
    last = ''
    for attempt in range(3):
        for srv in SERVERS:
            try:
                req = urllib.request.Request(srv, data=urllib.parse.urlencode({'data': q}).encode(),
                                             headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=660) as r:
                    j = json.loads(r.read().decode('utf-8'))
                rem = j.get('remark', '')
                if 'error' in rem.lower():
                    raise RuntimeError('remark: ' + rem[:120])
                els = j.get('elements')
                if not isinstance(els, list) or len(els) < 15:
                    raise RuntimeError(f'zu wenige Elemente ({0 if not isinstance(els, list) else len(els)})')
                print(f'{state}: {len(els)} Elemente von {urllib.parse.urlparse(srv).hostname}', flush=True)
                return els
            except Exception as e:
                last = f'{urllib.parse.urlparse(srv).hostname}: {e}'
                print(f'{state}: Versuch {attempt + 1} fehlgeschlagen – {last}', flush=True)
                time.sleep(5)
        time.sleep(30 * (attempt + 1))
    raise SystemExit(f'{state} nicht ladbar ({last}) – Daten bleiben unverändert')


def convert(e):
    t = e.get('tags') or {}
    lat = e.get('lat', (e.get('center') or {}).get('lat'))
    lon = e.get('lon', (e.get('center') or {}).get('lon'))
    if lat is None or lon is None:
        return None
    if t.get('disused') == 'yes' or any(k.startswith(('disused:', 'abandoned:')) for k in t if k in ('disused:amenity', 'abandoned:amenity')):
        return None
    txt = ' '.join(filter(None, [t.get('brand'), t.get('operator'), t.get('name'), t.get('post_office:brand'),
                                 t.get('post_office:service_provider'), t.get('network'), t.get('parcel_locker:brand')]))
    if t.get('amenity') == 'parcel_locker':
        typ = 0
    elif t.get('post_office') == 'post_partner' or t.get('shop'):
        typ = 1
    else:
        typ = 2
    name = t.get('name') or t.get('brand') or t.get('operator') or ['Paketautomat', 'Paketshop', 'Filiale'][typ]
    if t.get('ref') and t['ref'] not in name:
        name += ' ' + t['ref']
    cars = [c for c, rx in CARRIERS if re.search(rx, txt or name, re.I)] or ['Sonstige']
    feat = []
    if t.get('parcel_pickup') == 'yes': feat.append('Abholung')
    if t.get('parcel_mail_in') == 'yes': feat.append('Einlieferung/Versand')
    if t.get('parcel_pickup') == 'no': feat.append('keine Abholung')
    if t.get('parcel_mail_in') == 'no': feat.append('kein Versand')
    if t.get('indoor') == 'yes': feat.append('im Gebäude')
    if t.get('covered') == 'yes': feat.append('überdacht')
    if t.get('wheelchair'): feat.append('Rollstuhl: ' + t['wheelchair'])
    feat += ['Zahlung: ' + k[8:] for k in sorted(t) if k.startswith('payment:') and t[k] == 'yes']
    street = ' '.join(filter(None, [t.get('addr:street'), t.get('addr:housenumber')]))
    city = ' '.join(filter(None, [t.get('addr:postcode'), t.get('addr:city')]))
    addr = ', '.join(filter(None, [street, city]))
    return [e['type'][0] + str(e['id']), round(lat, 5), round(lon, 5), name, typ, ','.join(cars), addr,
            t.get('opening_hours', ''), '|'.join(feat)]


def main():
    rows = {}
    for st in STATES:
        for e in query(st):
            r = convert(e)
            if r:
                rows[r[0]] = r  # doppelte Objekte an Landesgrenzen nur einmal
        time.sleep(10)  # Server schonen
    if len(rows) < 5000:
        raise SystemExit(f'Nur {len(rows)} Standorte – unplausibel, Daten bleiben unverändert')
    tiles = {}
    for r in sorted(rows.values(), key=lambda r: r[0]):
        k = f'{math.floor(r[1] * 2)}_{math.floor(r[2] * 2)}'
        tiles.setdefault(k, []).append(r)
    new = {k: json.dumps(v, ensure_ascii=False, separators=(',', ':')) for k, v in tiles.items()}
    changed = False
    tdir = os.path.join(OUT, 't')
    old_names = set(os.listdir(tdir)) if os.path.isdir(tdir) else set()
    if old_names != {k + '.json' for k in new}:
        changed = True
    else:
        for k, s in new.items():
            with open(os.path.join(tdir, k + '.json'), encoding='utf-8') as f:
                if f.read() != s:
                    changed = True
                    break
    if not changed:
        print(f'Unverändert: {len(rows)} Standorte in {len(tiles)} Kacheln')
        out_flag('false')
        return
    if os.path.isdir(tdir):
        shutil.rmtree(tdir)
    os.makedirs(tdir)
    for k, s in new.items():
        with open(os.path.join(tdir, k + '.json'), 'w', encoding='utf-8') as f:
            f.write(s)
    gen = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    with open(os.path.join(OUT, 'index.json'), 'w', encoding='utf-8') as f:
        json.dump({'generated': gen, 'count': len(rows), 'tile': 0.5, 'tiles': sorted(tiles)}, f, separators=(',', ':'))
    print(f'Geschrieben: {len(rows)} Standorte in {len(tiles)} Kacheln ({gen})')
    out_flag('true')


def out_flag(v):
    p = os.environ.get('GITHUB_OUTPUT')
    if p:
        with open(p, 'a') as f:
            f.write(f'changed={v}\n')


if __name__ == '__main__':
    main()
