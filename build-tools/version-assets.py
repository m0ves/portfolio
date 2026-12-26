#!/usr/bin/env python3
"""Version local stylesheet/entry scripts and authored module dependencies across Pages.
Run: python build-tools/version-assets.py
Check: python build-tools/version-assets.py --check

Asset version = first 12 bytes of SHA-256, encoded in hex. Existing bare-specifier
import maps (e.g. Three.js) are retained; URL-like entries for authored reachable
ES modules prevent old cached domain/viewer code being used by a fresh entry.
Vendor files, source modules, binaries and non-HTML files are never modified.
"""
from __future__ import annotations
import argparse, hashlib, html, json, os, re
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git','node_modules','__pycache__','.venv','vendor','verification','tests'}
TAG = re.compile(r"<(script|link)\b[^>]*>", re.IGNORECASE)
ATTRIBUTE = re.compile(r"(?P<prefix>\b(?P<name>src|href)\s*=\s*)(?P<quote>[\"'])(?P<url>[^\"']*)(?P=quote)",re.IGNORECASE)
IMPORT = re.compile(r"(?:\bfrom\s*|\bimport\s*(?:\(\s*)?)([\"'])(\.{1,2}/[^\"']+)\1")
MAP = re.compile(r'(<script\b[^>]*\btype\s*=\s*["\']importmap["\'][^>]*>)(.*?)(</script\s*>)',re.I|re.S)
GENERATED = '<!-- Portfolio asset version map -->'

def local_asset(page:Path, ref:str)->tuple[Path,object]|None:
    parsed=urlsplit(html.unescape(ref))
    if parsed.scheme or parsed.netloc or not parsed.path:return None
    if Path(parsed.path).suffix.lower() not in {'.css','.js','.mjs'}:return None
    if parsed.path.startswith('/'):raise ValueError(f'Use relative asset path in {page.relative_to(ROOT)}: {parsed.path}')
    asset=(page.parent/unquote(parsed.path)).resolve()
    asset.relative_to(ROOT)
    if not asset.is_file():raise FileNotFoundError(f'Missing asset in {page.relative_to(ROOT)}: {parsed.path}')
    return asset,parsed

def digest(asset,assets):
    if asset not in assets:assets[asset]=hashlib.sha256(asset.read_bytes()).digest()[:12].hex()
    return assets[asset]

def versioned_ref(parsed,asset,assets):
    query=[(key,value) for key,value in parse_qsl(parsed.query,keep_blank_values=True) if key!='v']
    query.append(('v',digest(asset,assets)))
    return urlunsplit(('', '', parsed.path, urlencode(query), parsed.fragment))

def authored_dependencies(entries:set[Path])->set[Path]:
    visited=set();deps=set();pending=list(entries)
    while pending:
        module=pending.pop()
        if module in visited:continue
        visited.add(module)
        if SKIP.intersection(module.relative_to(ROOT).parts) or module.stat().st_size>500_000:continue
        text=module.read_text(encoding='utf-8-sig')
        for match in IMPORT.finditer(text):
            pair=local_asset(module,match[2])
            if not pair:continue
            asset,_=pair
            if asset.suffix.lower() not in {'.js','.mjs'} or SKIP.intersection(asset.relative_to(ROOT).parts):continue
            deps.add(asset);pending.append(asset)
    return deps

def local_map(page,entries,assets):
    result={}
    for mod in sorted(authored_dependencies(entries)):
        path=os.path.relpath(mod,page.parent).replace(os.sep,'/')
        if not path.startswith('.'):path='./'+path
        result[path]=path+'?v='+digest(mod,assets)
    return result

def versioned_page(page:Path,assets:dict[Path,str])->tuple[str,int]:
    text=page.read_bytes().decode('utf-8')
    newline='\r\n' if '\r\n' in text else '\n'
    references=0;entries=set()
    def replace_tag(match):
        attr_name='src' if match[1].lower()=='script' else 'href'
        def replace_attr(attribute):
            nonlocal references
            if attribute['name'].lower()!=attr_name:return attribute[0]
            pair=local_asset(page,attribute['url'])
            if not pair:return attribute[0]
            asset,parsed=pair
            if attr_name=='src' and asset.suffix.lower() in {'.js','.mjs'}:entries.add(asset)
            references+=1
            url=versioned_ref(parsed,asset,assets)
            return attribute['prefix']+attribute['quote']+html.escape(url,quote=True)+attribute['quote']
        return ATTRIBUTE.sub(replace_attr,match[0])
    out=TAG.sub(replace_tag,text)
    mapping=local_map(page,entries,assets)
    match=MAP.search(out)
    if match:
        data=json.loads(match[2]);imports=data.setdefault('imports',{})
        # Remove generated relative content-addressed entries; retain existing
        # bare-specifier maps and other user-prescribed mappings unchanged.
        for key,value in list(imports.items()):
            if (key.startswith(('./','../')) and isinstance(value,str)
                and value.startswith(key+'?v=') and re.fullmatch(r'[0-9a-f]{24}',value.rsplit('?v=',1)[-1])):
                del imports[key]
        imports.update(mapping)
        if not imports and not data.get('scopes') and GENERATED in out:
            out=out[:match.start()]+out[match.end():]
            out=out.replace(GENERATED+newline,'')
        else:
            body=json.dumps(data,ensure_ascii=False,separators=(',',':'),sort_keys=True)
            out=out[:match.start()]+match[1]+body+match[3]+out[match.end():]
    elif mapping:
        body=json.dumps({'imports':mapping},ensure_ascii=False,separators=(',',':'),sort_keys=True)
        # Import maps must be registered before modules, including dynamic imports
        # initiated by a defer script in the head.
        first=re.search(r'<script\b',out,re.I)
        if not first:raise ValueError(f'No script entry in {page.relative_to(ROOT)}')
        markup=GENERATED+newline+'<script type="importmap">'+body+'</script>'+newline
        out=out[:first.start()]+markup+out[first.start():]
    # modulepreload can resolve its dependency graph immediately. The import
    # map must precede those hints, not merely the entry module script.
    match=MAP.search(out)
    preload=re.search(r'<link\b[^>]*\brel\s*=\s*["\']modulepreload["\'][^>]*>',out,re.I)
    if match and preload and preload.start()<match.start() and GENERATED in out:
        marker=out.find(GENERATED)
        if marker<match.start():
            end=match.end()
            if out[end:end+len(newline)]==newline:end+=len(newline)
            markup=out[marker:end]
            out=out[:marker]+out[end:]
            index=preload.start()
            out=out[:index]+markup+out[index:]
    references+=len(mapping)
    return out,references

def main()->int:
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    pages=sorted(p for p in ROOT.rglob('index.html') if not SKIP.intersection(p.relative_to(ROOT).parts))
    assets={};updates=[];references=0
    for page in pages:
        updated,count=versioned_page(page,assets);references+=count
        if updated!=page.read_bytes().decode('utf-8'):updates.append((page,updated))
    if args.check:
        if updates:
            print('Stale asset versions: '+', '.join(str(page.relative_to(ROOT)) for page,_ in updates));return 1
        print(f'Current: {len(pages)} pages, {references} references, {len(assets)} assets.');return 0
    for page,updated in updates:page.write_bytes(updated.encode('utf-8'))
    print(f'Updated {len(updates)} pages; versioned {references} references to {len(assets)} assets.')
    return 0
if __name__=='__main__':raise SystemExit(main())
