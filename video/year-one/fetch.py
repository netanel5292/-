#!/usr/bin/env python3
"""Download the source media for the year-one film into $JJ_VIDEO_WORK/media_n.
usage: fetch.py ids.json      (ids.json maps "title|size" -> Google Drive file id)
Build ids.json by listing the Drive folder "מדיה לעריכה" with the Drive connector (title, fileSize, id).
The folder is shared by link, so files download directly; nothing here stores the ids.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get('JJ_VIDEO_WORK', '/tmp/jj-video')
ids = json.load(open(sys.argv[1]))
man = json.load(open(HERE + '/manifest.json'))
os.makedirs(WORK + '/media_n', exist_ok=True)


def get(m):
    out = f"{WORK}/media_n/{m['file']}"
    if os.path.exists(out) and os.path.getsize(out) == m['size']:
        return 'have'
    fid = ids.get(f"{m['title']}|{m['size']}")
    if not fid:
        return 'no id'
    url = f'https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t'
    for _ in range(3):
        subprocess.run(['curl', '-sS', '-L', '-m', '900', '-o', out, url])
        if os.path.exists(out) and os.path.getsize(out) == m['size']:
            return 'ok'
    return 'FAIL'


with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(get, man))
print({k: res.count(k) for k in set(res)})
