"""Deterministic original procedural wood modulation texture, no external asset."""
from pathlib import Path
import numpy as np
from PIL import Image
rng=np.random.default_rng(87012)
w,h=1024,512
x,y=np.meshgrid(np.linspace(0,1,w), np.linspace(0,1,h))
def noise(rows,cols):
    grid=Image.fromarray(np.uint8(rng.random((rows,cols))*255))
    return np.asarray(grid.resize((w,h),Image.Resampling.BICUBIC),dtype=float)/255
phase=y*94+2.7*np.sin(x*5.7+y*4)+.47*np.sin(x*14+y*22)+3.6*(noise(8,12)-.5)
ridges=np.maximum(0,np.cos(phase*2*np.pi))**14
broader=(np.cos((phase*.21+.4*noise(13,5))*2*np.pi)*.5+.5)
fine=noise(512,70)*.55+noise(512,180)*.45
fiber=noise(94,8)
lum=.88-.13*ridges-.065*broader+.08*(fiber-.5)+.055*(fine-.5)
# Fine pore variation is elongated along grain; no image-derived texture.
lum=np.clip(lum,.6,.98)
img=np.uint8(np.repeat(lum[:,:,None],3,axis=2)*255)
Image.fromarray(img).save(Path(__file__).with_name('grain.webp'),quality=83,method=6)
