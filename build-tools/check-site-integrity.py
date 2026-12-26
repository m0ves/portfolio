#!/usr/bin/env python3
"""Check all HTML routes and static local asset references in a Pages project.
External links are counted, not fetched. Fragments may be app routes; report
unresolved static fragments separately rather than pretending they are always dead.
"""
from __future__ import annotations
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit,unquote
from collections import Counter
import argparse, re, json, xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
BASE='https://m0ves.github.io/portfolio/'
ORIGIN=urlsplit(BASE).netloc
PREFIX=urlsplit(BASE).path
SKIP={'.git','node_modules','__pycache__','.venv','vendor','verification','tests'}
class Document(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.refs=[];self.ids=[];self.meta=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if a.get('id'):self.ids.append(a['id'])
  if tag=='a' and a.get('name'):self.ids.append(a['name'])
  for k in ('href','src','poster','action'):
   if a.get(k):self.refs.append((f'{tag}.{k}',a[k],self.getpos()[0]))
  if a.get('srcset'):
   if not a['srcset'].lstrip().startswith('data:'):
    for part in a['srcset'].split(','):
     if part.split():self.refs.append(('srcset',part.strip().split()[0],self.getpos()[0]))
  if tag=='meta' and a.get('property') in ('og:image','og:url') and a.get('content'):
   self.refs.append((a['property'],a['content'],self.getpos()[0]))
def relative(root,p):return p.relative_to(root).as_posix()
def gather(root,suffixes):return [p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in suffixes and not SKIP.intersection(p.relative_to(root).parts)]
def audit(root):
 root=root.resolve();docs={};hard=[];warn=[];external=Counter();counts=Counter()
 for p in sorted(gather(root,{'.html'})):
  doc=Document()
  try:doc.feed(p.read_text(encoding='utf-8-sig'))
  except UnicodeError as e:hard.append({'source':relative(root,p),'problem':str(e)});continue
  docs[p]=doc
  for ident,n in Counter(doc.ids).items():
   if n>1:hard.append({'source':relative(root,p),'problem':'duplicate-id','id':ident,'count':n})
 def check(source,kind,ref,line=0):
  if not ref or ref.startswith(('data:','blob:','javascript:','mailto:','tel:','about:')):return
  joined=urlsplit(urljoin(BASE+relative(root,source),ref))
  if joined.scheme not in ('http','https'):return
  if joined.netloc!=ORIGIN:
   external[joined.netloc]+=1;return
  item={'source':relative(root,source),'kind':kind,'reference':ref,'line':line}
  if not joined.path.startswith(PREFIX):hard.append({**item,'problem':'escapes project URL prefix'});return
  dest=(root/unquote(joined.path[len(PREFIX):])).resolve()
  if not dest.is_relative_to(root):hard.append({**item,'problem':'escapes local project'});return
  if dest.is_dir():dest=dest/'index.html'
  counts[kind]+=1
  if not dest.is_file():hard.append({**item,'problem':'missing local file','target':relative(root,dest)});return
  if joined.fragment and dest in docs and kind in ('a.href',):
   fragment=unquote(joined.fragment)
   if fragment not in docs[dest].ids:
    warn.append({**item,'problem':'fragment not in static HTML (could be app route)','target':relative(root,dest),'fragment':fragment})
 for p,doc in docs.items():
  for kind,ref,line in doc.refs:check(p,kind,ref,line)
 for p in sorted(gather(root,{'.css'})):
  text=re.sub(r'/\*.*?\*/','',p.read_text(encoding='utf-8-sig'),flags=re.S)
  for m in re.finditer(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)]*))\s*\)",text,re.I):
   ref=(m.group(1) or m.group(2) or m.group(3) or '').strip()
   if not ref.startswith('#'):check(p,'css.url',ref,text.count('\n',0,m.start())+1)
 for p in sorted(gather(root,{'.js','.mjs'})):
  if p.stat().st_size>500_000:continue
  text=p.read_text(encoding='utf-8-sig')
  for m in re.finditer(r'(?:\bfrom\s*|\bimport\s*(?:\(\s*)?)(["\'])(\.{1,2}/[^"\']+)\1',text):
   check(p,'js.import',m.group(2),text.count('\n',0,m.start())+1)
 sitemap=root/'sitemap.xml'
 if sitemap.is_file():
  try:
   for item in ET.parse(sitemap).getroot().findall('.//{*}loc'):
    check(sitemap,'sitemap.loc',item.text or '')
  except ET.ParseError as e:hard.append({'source':'sitemap.xml','problem':str(e)})
 return {'ok':not hard,'pages':len(docs),'local_references':sum(counts.values()),'types':dict(counts),'external_domains':dict(external),'hard_failures':hard,'fragment_warnings':warn}
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',type=Path,default=ROOT);parser.add_argument('--report',type=Path);args=parser.parse_args()
 result=audit(args.root);out=json.dumps(result,ensure_ascii=False,indent=2)
 if args.report:args.report.write_text(out+'\n')
 print(out);return 0 if result['ok'] else 1
if __name__=='__main__':raise SystemExit(main())
