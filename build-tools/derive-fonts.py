#!/usr/bin/env python3
"""Lossless glyph subsets of the existing OFL Unbounded variable font.
Run with fontTools + brotli installed. Original font and license are retained.
The display subset covers Latin, Cyrillic, common punctuation/symbols present
in original. The original remains a CSS fallback for other original glyphs.
"""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools import subset
root=Path(__file__).resolve().parents[1]/'shared/fonts'
src=root/'unbounded.woff2'
for name,filename,selector in [
 ('Portfolio Brand','portfolio-brand.woff2',lambda code:chr(code) in 'm0ves.'),
 ('Portfolio Display','portfolio-display.woff2',lambda code: 0x20<=code<=0x024F or 0x0400<=code<=0x052F or 0x2000<=code<=0x206F or 0x20A0<=code<=0x20CF or 0x2100<=code<=0x214F or 0x2190<=code<=0x21FF or 0x2200<=code<=0x22FF or 0x25A0<=code<=0x25FF)
]:
 font=TTFont(src);original=set(font.getBestCmap());codes={c for c in original if selector(c)}
 options=subset.Options();options.layout_features=['*'];options.name_IDs=['*'];options.name_languages=['*'];options.name_legacy=True;options.recalc_bounds=True;options.recalc_timestamp=False
 sub=subset.Subsetter(options=options);sub.populate(unicodes=codes);sub.subset(font)
 # Keep source license/credits, rename the derivative families to avoid reserved-name ambiguity.
 for record in list(font['name'].names):
  if record.nameID in (1,4,6,16,21):
   value=name.replace(' ','-') if record.nameID==6 else name
   font['name'].setName(value,record.nameID,record.platformID,record.platEncID,record.langID)
 path=root/filename;font.flavor='woff2';font.save(path)
 check=TTFont(path)
 assert set(check.getBestCmap())==codes
 assert 'fvar' in check and check['fvar'].axes[0].axisTag=='wght'
 print(filename,path.stat().st_size,len(codes))
