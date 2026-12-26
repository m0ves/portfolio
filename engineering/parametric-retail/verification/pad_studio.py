"""Desktop aspect 16:10: mirror-pad only the original empty studio sides."""
from pathlib import Path
from PIL import Image
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
for name in ["compact","atelier","gallery"]:
 p=ROOT/"assets"/(name+".webp")
 im=np.array(Image.open(p).convert("RGB"))
 w=im.shape[1];ow=int(im.shape[0]*1.6);pad=(ow-w)//2
 wide=np.pad(im,((0,0),(pad,ow-w-pad),(0,0)),mode="reflect")
 Image.fromarray(wide).save(ROOT/"assets"/(name+"_wide.webp"),quality=91,method=6)
