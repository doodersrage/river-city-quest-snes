#!/usr/bin/env python3
"""Make the manual: RiverCityQuest-Manual.pdf (5x7 inch pages, for the screen) and
RiverCityQuest-Manual-Booklet.pdf (the same, two to a side of letter paper, to print on both sides, fold and staple).
Needs Pillow, fontTools, pypdf, the Noto Sans font and Chromium.
Usage: build.py <work-dir> <out-dir> [es]   (es: the Spanish one, RiverCityQuest-Manual-ES*.pdf)
The screenshots are in manual/shots; manual/shots-es has the ones with words in them, in Spanish."""
import os, shutil, subprocess, sys
import pages

ES = sys.argv[3:] == ['es']
NAME = 'RiverCityQuest-Manual' + ('-ES' if ES else '')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
work, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
assets = os.path.join(work, 'assets')
os.makedirs(assets, exist_ok=True)
os.makedirs(out, exist_ok=True)


def run(*a):
    subprocess.run(a, check=True)


run(sys.executable, os.path.join(HERE, 'assets.py'), assets)
run(sys.executable, os.path.join(HERE, 'cover.py'), assets, os.path.join(assets, 'cover.png'))
run(sys.executable, os.path.join(HERE, 'cover.py'), assets, os.path.join(assets, 'story.png'), 'story')
# the bus ride's map of the city (mode7map.py writes its data too, so give it a copy)
tmp = os.path.join(work, 'data')
shutil.rmtree(tmp, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, 'data'), tmp)
run(sys.executable, os.path.join(ROOT, 'tools', 'mode7map.py'), tmp, os.path.join(assets, 'm7.png'))
from PIL import Image
Image.open(os.path.join(assets, 'm7.png')).crop((16, 16, 500, 420)).save(os.path.join(assets, 'map.png'))
shutil.rmtree(os.path.join(work, 'shots'), ignore_errors=True)
shutil.copytree(os.path.join(ROOT, 'manual', 'shots'), os.path.join(work, 'shots'))
if ES:
    shutil.copytree(os.path.join(ROOT, 'manual', 'shots-es'), os.path.join(work, 'shots'), dirs_exist_ok=True)
# PDF viewers blur small pictures when they enlarge them: make every pixel a block of them first
for d, n in ((assets, 10), (os.path.join(work, 'shots'), 4)):
    for f in os.listdir(d):
        if f.endswith('.png') and f not in ('cover.png', 'story.png', 'm7.png'):
            p = os.path.join(d, f)
            im = Image.open(p)
            s = 3 if f == 'map.png' else n
            im.resize((im.width * s, im.height * s), Image.NEAREST).save(p, optimize=True)
shutil.copy(os.path.join(HERE, 'style.css'), work)
with open(os.path.join(work, 'manual.html'), 'w') as f:
    if ES:
        import pages_es
        f.write(pages.html(pages_es.build, 'es', pages_es.TITLE))
    else:
        f.write(pages.html())
pdf = os.path.join(out, NAME + '.pdf')
run(os.environ.get('CHROMIUM', 'chromium'), '--headless', '--disable-gpu', '--no-pdf-header-footer',
    '--allow-file-access-from-files', '--user-data-dir=' + os.path.join(work, 'chromium'),
    '--print-to-pdf=' + pdf, 'file://' + os.path.join(work, 'manual.html'))

from pypdf import PdfReader, PdfWriter, Transformation
META = {'/Title': 'River City Quest: Instruction Booklet', '/Author': 'doodersrage',
        '/Subject': 'The manual for the SNES game'}
if ES:
    META.update({'/Title': 'River City Quest: Manual de instrucciones', '/Subject': 'El manual del juego de SNES'})
src = PdfReader(pdf)
n = len(src.pages)
assert n % 4 == 0, f'{n} pages: a booklet needs a multiple of 4'
assert all(abs(float(p.mediabox.width) - 360) < 1 and abs(float(p.mediabox.height) - 504) < 1 for p in src.pages)
w = PdfWriter(clone_from=src)
w.add_metadata(META)
w.write(pdf)

src = PdfReader(pdf)
w = PdfWriter()
PW, PH = 792, 612                                     # letter, on its side
x0, y0 = (PW - 720) / 2, (PH - 504) / 2
for s in range(n // 2):
    left, right = (n - 1 - s, s) if s % 2 == 0 else (s, n - 1 - s)
    sheet = w.add_blank_page(PW, PH)
    sheet.merge_transformed_page(src.pages[left], Transformation().translate(x0, y0))
    sheet.merge_transformed_page(src.pages[right], Transformation().translate(x0 + 360, y0))
w.add_metadata(dict(META, **{'/Title': META['/Title'] + (' (para imprimir y doblar)' if ES else ' (to print and fold)')}))
w.compress_identical_objects()
w.write(os.path.join(out, NAME + '-Booklet.pdf'))
print(n, 'pages;', n // 4, 'sheets of paper')
