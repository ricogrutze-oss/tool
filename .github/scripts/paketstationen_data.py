#!/usr/bin/env python3
"""Liest alle Paketautomaten, Paketshops und Postfilialen in Deutschland aus dem OpenStreetMap-Auszug (Geofabrik,
vorher mit osmium gefiltert und als GeoJSON-Sequenz exportiert, siehe Workflow paketstationen-data.yml)
und legt sie als kleine Kacheln (0,5° x 0,5°) unter paketstationen/data/ ab.
Die App lädt dann nur die Kacheln rund um den Standort vom eigenen Server – schnell und unabhängig davon,
ob die öffentlichen Overpass-Server gerade überlastet sind.
Aufruf im Repo-Hauptordner: python .github/scripts/paketstationen_data.py stations.geojsonseq
Schreibt nur, wenn sich die Daten geändert haben. Bricht ohne Änderung ab, wenn die Daten unplausibel wenige sind."""
import json, os, re, sys, math, shutil, datetime

ROOT = os.getcwd()
OUT = os.path.join(ROOT, 'paketstationen', 'data')
CARRIERS = [('DHL', r'\b(dhl|deutsche post|packstation|poststation|postfiliale|paketbox)\b'),
            ('Hermes', r'hermes'), ('DPD', r'\bdpd\b|pickup'), ('UPS', r'\bups\b'),
            ('GLS', r'\bgls\b'), ('Amazon', r'amazon')]


def center(g):
    t, c = g.get('type'), g.get('coordinates')
    if t == 'Point':
        return c[1], c[0]
    pts = []
    def walk(x):
        if isinstance(x, list) and x and isinstance(x[0], (int, float)):
            pts.append(x)
        elif isinstance(x, list):
            for y in x:
                walk(y)
    walk(c)
    if not pts:
        return None, None
    return sum(p[1] for p in pts) / len(pts), sum(p[0] for p in pts) / len(pts)


def features(path):
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip().lstrip('\x1e')
            if not line:
                continue
            ft = json.loads(line)
            t = ft.get('properties') or {}
            uid = str(ft.get('id') or t.pop('@id', ''))
            if not uid or not (t.get('amenity') in ('parcel_locker', 'post_office') or 'post_office' in t):
                continue
            lat, lon = center(ft.get('geometry') or {})
            yield {'type': {'n': 'node', 'w': 'way', 'r': 'relation', 'a': 'way'}.get(uid[0], 'node'), 'id': uid[1:],
                   'lat': lat, 'lon': lon, 'tags': t}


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
    nm = t.get('name') or t.get('brand') or t.get('operator') or ''
    cars = [c for c, rx in CARRIERS if re.search(rx, txt or nm, re.I)] or ['Sonstige']
    if t.get('amenity') == 'parcel_locker':
        typ = 0
    elif t.get('post_office') == 'bureau' or (cars == ['DHL'] and not t.get('shop') and t.get('post_office') != 'post_partner'):
        typ = 2  # Postfiliale
    else:
        typ = 1  # Paketshop (Partner-Annahmestelle)
    name = nm or ['Paketautomat', 'Paketshop', 'Filiale'][typ]
    if t.get('ref') and t['ref'] not in name:
        name += ' ' + t['ref']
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
    for e in features(sys.argv[1]):
        r = convert(e)
        if r:
            rows[r[0]] = r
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
