#!/usr/bin/env python3
"""Erzeugt tools.json aus den Tool-Ordnern (Ordner mit index.html, optional meta.json).
Die Toolbox liest diese Datei vom selben Server und braucht dadurch weder api.github.com noch raw.githubusercontent.com
(im Firmennetz oft gesperrt oder durch das Anfrage-Limit blockiert). Aufruf im Repo-Hauptordner: python .github/scripts/build_tools.py"""
import json, os, re, sys

root = os.getcwd()
tools = []
for name in sorted(os.listdir(root), key=str.lower):
    p = os.path.join(root, name)
    if name.startswith('.') or not os.path.isdir(p) or not os.path.isfile(os.path.join(p, 'index.html')):
        continue
    meta = {}
    mp = os.path.join(p, 'meta.json')
    if os.path.isfile(mp):
        try:
            with open(mp, encoding='utf-8') as f:
                meta = json.load(f)
        except Exception as e:
            print(f'meta.json in {name} nicht lesbar: {e}', file=sys.stderr)
    if meta.get('hidden') is True:
        continue
    tools.append({
        'folder': name,
        'title': meta.get('title') or meta.get('name') or name,
        'description': meta.get('description') or '',
        'icon': meta.get('icon') or '🔧',
    })

# --- tools.json schreiben ---------------------------------------------------------------------------------------
# "generated" ändert sich nur, wenn sich die Liste wirklich ändert (sonst würde jeder Lauf einen neuen Commit erzeugen).
# Die Toolbox vergleicht damit die Liste vom Server mit der in index.html eingebauten Liste und erkennt so eine
# veraltete tools.json (z. B. durch einen Firmen-Proxy oder Zwischenspeicher).
import datetime
out = os.path.join(root, 'tools.json')
gen = None
if os.path.isfile(out):
    try:
        with open(out, encoding='utf-8') as f:
            o = json.load(f)
        if o.get('tools') == tools and o.get('generated'):
            gen = o['generated']
    except Exception:
        pass
if not gen:
    gen = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

new = json.dumps({'generated': gen, 'count': len(tools), 'tools': tools}, ensure_ascii=False, indent=1) + '\n'
old = ''
if os.path.isfile(out):
    with open(out, encoding='utf-8') as f:
        old = f.read()
if new != old:
    with open(out, 'w', encoding='utf-8') as f:
        f.write(new)
    print(f'tools.json aktualisiert: {len(tools)} Tools ({gen})')
else:
    print(f'tools.json unverändert: {len(tools)} Tools ({gen})')

# --- gleiche Liste fest in die Toolbox (index.html) einbauen -------------------------------------------------------
ip = os.path.join(root, 'index.html')
if os.path.isfile(ip):
    with open(ip, encoding='utf-8') as f:
        html = f.read()
    snap = json.dumps({'generated': gen, 'tools': tools}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    pat = re.compile(r'(<script type="application/json" id="toolsSnap">)(.*?)(</script>)', re.S)
    if pat.search(html):
        html2 = pat.sub(lambda m: m.group(1) + snap + m.group(3), html, count=1)
        if html2 != html:
            with open(ip, 'w', encoding='utf-8') as f:
                f.write(html2)
            print('index.html: eingebaute Liste aktualisiert')
    else:
        print('index.html: Marker toolsSnap fehlt', file=sys.stderr)
