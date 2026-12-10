"""Platforms the owner saw himself that JustWatch France does not list (2026-12-10: Inazuma Eleven GO on Prime Video).
maj/donnees/manual_plats.json = {row: [[platform, link], ...]}; each is added to the row's info (w, fr) after the JustWatch pass.
usage: python3 add_manual.py DIR"""
import json, os, sys
DIR = sys.argv[1]; PER = 512
M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', 'manual_plats.json'), encoding='utf-8'))
shards = {}
for k, offs in M.items():
    n = int(k) // PER
    if n not in shards: shards[n] = json.load(open(os.path.join(DIR, 'info', f'a{n}.json'), encoding='utf-8'))
    e = shards[n].setdefault(k, {}); w = e.setdefault('w', [])
    for p, url in offs:
        if not any(x[0] == p for x in w): w.append([p, url, '', None, None])
    e['fr'] = 1
for n, o in shards.items():
    json.dump(o, open(os.path.join(DIR, 'info', f'a{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('manual platforms', len(M))
