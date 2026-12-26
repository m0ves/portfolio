"""Reproducible image finish; single-frame NLMeans via ffmpeg then WebP for website."""
import subprocess,tempfile
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parent
for png in sorted((root/"assets").glob("*.png")):
 with tempfile.TemporaryDirectory() as td:
  x=Path(td)/"finished.png"
  subprocess.run(["ffmpeg","-v","error","-y","-threads","2","-i",str(png),"-vf","nlmeans=s=3.0:p=5:r=11","-frames:v","1","-threads","2",str(x)],check=True)
  Image.open(x).convert("RGB").save(png.with_suffix(".webp"),quality=86,method=6)
