#!/usr/bin/env python3
"""Erzeugt tools.json aus den Tool-Ordnern (Ordner mit index.html, optional meta.json).
Die Toolbox liest diese Datei vom selben Server und braucht dadurch weder api.github.com noch raw.githubusercontent.com
(im Firmennetz oft gesperrt oder durch das Anfrage-Limit blockiert). Aufruf im Repo-Hauptordner: python .github/scripts/build_tools.py"""
import json, os, sys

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

out = os.path.join(root, 'tools.json')
new = json.dumps({'tools': tools}, ensure_ascii=False, indent=1) + '\n'
old = ''
if os.path.isfile(out):
    with open(out, encoding='utf-8') as f:
        old = f.read()
if new != old:
    with open(out, 'w', encoding='utf-8') as f:
        f.write(new)
    print(f'tools.json aktualisiert: {len(tools)} Tools')
else:
    print(f'tools.json unverändert: {len(tools)} Tools')
