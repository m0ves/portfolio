#!/usr/bin/env python3
"""Import only catalogued CC0 assets; store real local files and content hashes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'public' / 'materials'
CATALOG = json.loads((ROOT / 'stock-assets.json').read_text())
MANIFEST = OUT / 'provenance.json'
USER_AGENT = 'm0ves-portfolio-render-lab/1.0 (small static asset import)'
LIMIT = 20 * 1024 * 1024
ALLOWED = {'api.polyhaven.com', 'dl.polyhaven.org', 'ambientcg.com',
           'www.ambientcg.com', 'acg-download.struffelproductions.com',
           'acg-media.struffelproductions.com', 'cdn.ambientcg.com'}

def fetch(url, limit=LIMIT):
    p = urlparse(url)
    if p.scheme != 'https' or p.hostname not in ALLOWED:
        raise ValueError(f'Unexpected asset source: {url}')
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': USER_AGENT}), timeout=45) as response:
                target = urlparse(response.geturl())
                if target.scheme != 'https' or target.hostname not in ALLOWED:
                    raise ValueError(f'Unexpected redirect: {target.hostname}')
                data = response.read(limit + 1)
            if not data or len(data) > limit:
                raise ValueError(f'Invalid download size: {url}')
            return data
        except (OSError, TimeoutError) as exc:
            if attempt == 2:
                raise
            print(f'Retrying {p.hostname}: {exc}', flush=True)
            time.sleep(2 ** attempt)

def poly_files(asset):
    return json.loads(fetch(f'https://api.polyhaven.com/files/{asset}', 2 * 1024 * 1024))

def poly_download(record):
    data = fetch(record['url'])
    if record.get('size') is not None and len(data) != record['size']:
        raise ValueError('Poly Haven size mismatch')
    if record.get('md5') and hashlib.md5(data).hexdigest() != record['md5']:
        raise ValueError('Poly Haven hash mismatch')
    return data

def validate(data, suffix):
    if suffix == '.jpg' and (not data.startswith(b'\xff\xd8') or not data.endswith(b'\xff\xd9')):
        raise ValueError('Not a complete JPEG')
    if suffix == '.hdr' and not data.startswith((b'#?RADIANCE', b'#?RGBE')):
        raise ValueError('Not a Radiance HDR file')

def write(item, path, data, source_url, original_name=None):
    target = OUT / path
    validate(data, target.suffix)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    rec = dict(path=path, asset=item['source'], provider=item['provider'],
               source_page=item['url'], source_url=source_url, license='CC0-1.0',
               bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if original_name:
        rec['original_name'] = original_name
    print(f'{path}: {len(data):,} bytes', flush=True)
    return rec

def import_ambient(item):
    asset = item['source']
    url = f'https://ambientcg.com/get?file={asset}_1K-JPG.zip'
    roles = {'color':'Color', 'normal':'NormalGL', 'roughness':'Roughness', 'metalness':'Metalness'}
    records = []
    with zipfile.ZipFile(io.BytesIO(fetch(url))) as z:
        for role in item['maps']:
            suffix = '_' + roles[role].lower() + '.jpg'
            matches = [i for i in z.infolist() if not i.is_dir() and
                       Path(i.filename).name.lower().endswith(suffix)]
            if len(matches) != 1 or matches[0].file_size > LIMIT:
                raise ValueError(f'{asset}: ambiguous/missing map {role}')
            data = z.read(matches[0])
            records.append(write(item, f"{item['id']}/{role}.jpg", data, url, matches[0].filename))
    return records

def import_poly(item):
    files = poly_files(item['source'])
    roles = {'color': ['Diffuse','diff'], 'normal': ['nor_gl'],
             'roughness': ['Rough','rough'], 'metalness': ['Metal','metal']}
    records = []
    for role in item['maps']:
        record = next((files[k]['1k']['jpg'] for k in roles[role]
                       if 'jpg' in files.get(k, {}).get('1k', {})), None)
        if record is None:
            raise ValueError(f"{item['source']}: missing {role}, keys={list(files)}")
        records.append(write(item, f"{item['id']}/{role}.jpg", poly_download(record), record['url']))
    return records

def expected_paths():
    return {f"{m['id']}/{role}.jpg" for m in CATALOG['materials'] for role in m['maps']} | {
        f"hdri/{e['id']}.hdr" for e in CATALOG['environments']}

def verify():
    records = json.loads(MANIFEST.read_text())['files']
    if {r['path'] for r in records} != expected_paths() or len(records) != len(expected_paths()):
        raise ValueError('Incomplete or unexpected asset manifest')
    total = 0
    for r in records:
        data = (OUT / r['path']).read_bytes()
        validate(data, Path(r['path']).suffix)
        if len(data) != r['bytes'] or hashlib.sha256(data).hexdigest() != r['sha256']:
            raise ValueError(f"Hash or size mismatch: {r['path']}")
        total += len(data)
    if total > 35 * 1024 * 1024:
        raise ValueError('Stock library exceeds 35 MiB')
    print(f'Verified {len(records)} actual stock files, {total:,} bytes', flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    if parser.parse_args().verify:
        verify()
        return
    records = []
    for item in CATALOG['materials']:
        records.extend(import_ambient(item) if item['provider'] == 'ambientCG' else import_poly(item))
    for item in CATALOG['environments']:
        record = poly_files(item['source'])['hdri']['1k']['hdr']
        records.append(write(item, f"hdri/{item['id']}.hdr", poly_download(record), record['url']))
    MANIFEST.write_text(json.dumps({'license': 'CC0-1.0', 'files': records}, indent=2) + '\n')
    verify()

if __name__ == '__main__':
    main()
