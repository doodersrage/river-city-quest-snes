#!/usr/bin/env python3
"""Make the box art, in boxart/:
  front.png, back.png              each side by itself (2100x1500)
  RiverCityQuest-BoxArt.pdf        to print: the front, the back and the four edges, with cut marks, on letter paper
Needs Pillow, fontTools, pypdf, the Noto Sans font and Chromium.
Usage: build.py <work-dir> <out-dir>   (the screenshots are in screenshots/)"""
import os, shutil, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
work, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
assets = os.path.join(work, 'assets')
for d in (assets, out):
    os.makedirs(d, exist_ok=True)
DEPTH = 1.125                      # the box is 7 x 5 x this, in inches


def run(*a):
    subprocess.run(a, check=True)


run(sys.executable, os.path.join(ROOT, 'tools', 'manual', 'assets.py'), assets)
run(sys.executable, os.path.join(HERE, 'scene.py'), assets, os.path.join(assets, 'scene.png'))
SHOTS = [('byrd-theatre', 'Explore 24 neighborhoods'), ('old-snapper', 'Battle seven bosses'),
         ('bus-ride', 'Ride the Mode 7 bus'), ('night', 'Play by day and night')]
SPRITES = ('granite', 'iron', 'brick', 'bronze')
for n, _ in SHOTS:                 # every pixel a block of them, so nothing blurs it
    im = Image.open(os.path.join(ROOT, 'screenshots', n + '.png')).convert('RGB')
    im.resize((im.width * 4, im.height * 4), Image.NEAREST).save(os.path.join(assets, 'shot-' + n + '.png'))
for n in SPRITES + ('hero_down', 'dogsit', 'vampire0', 'bat'):
    im = Image.open(os.path.join(assets, n + '.png'))
    im.resize((im.width * 10, im.height * 10), Image.NEAREST).save(os.path.join(assets, n + '.png'))

CSS = '''@font-face { font-family: RCQ; src: url(assets/rcq.ttf); }
* { box-sizing: border-box; margin: 0; padding: 0; } html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
img { image-rendering: pixelated; display: block; }
.face { width: 7in; height: 5in; position: relative; overflow: hidden; background: #10153a; color: #fff; font: 9.4pt/1.4 'Noto Sans', sans-serif; }
.logo { font-family: RCQ; line-height: 1; white-space: nowrap; }
.logo .a { color: #f2b134; } .logo .b { color: #fff4d8; }
.out { text-shadow: 2px 0 #4a1230, -2px 0 #4a1230, 0 2px #4a1230, 0 -2px #4a1230, 2px 2px #4a1230, -2px 2px #4a1230, 2px -2px #4a1230, -2px -2px #4a1230, 4px 5px 0 #a03c2e; }
.front .scene { position: absolute; inset: 0; width: 7in; height: 5in; }
.front .logo { position: absolute; left: .26in; top: .3in; } .front .a { font-size: 29pt; } .front .b { font-size: 52pt; margin-top: 7px; }
.front .sub { font: 9pt/1 RCQ; color: #fff; margin-top: 15px; text-shadow: 2px 2px 0 #10103a; }
.foot { position: absolute; left: 0; right: 0; bottom: 0; height: .33in; background: #a03c2e; border-top: .04in solid #f2b134; font: 7.6pt/.29in RCQ; display: flex; justify-content: space-between; padding: 0 .26in; }
.back { padding: .24in .3in; }
.back > * { position: relative; } .back h1 { font: 17.5pt/1.3 RCQ; text-shadow: 2.4px 2.4px 0 #a03c2e; color: #f2b134; } .back .lead { margin: 8px 0 13px; font-size: 10pt; line-height: 1.45; }
.shots { display: grid; grid-template-columns: repeat(4, 1fr); gap: .1in; } .shots img { width: 100%; border: 1.6px solid #f2b134; } .shots div { font: 700 8.4pt/1.25 'Noto Sans'; margin-top: 4px; text-align: center; color: #ffe7b0; }
.cols { display: grid; grid-template-columns: 1.08fr 1fr 1.18in; gap: .16in; margin-top: 16px; } .cols ul { list-style: none; } .cols li { padding-left: 11px; position: relative; margin-bottom: 3px; font-size: 8.7pt; line-height: 1.32; } .cols li::before { content: ''; position: absolute; left: 0; top: 5px; width: 5px; height: 5px; background: #f2b134; }
.who { display: flex; align-items: flex-end; justify-content: center; gap: .12in; }
.legal { position: absolute !important; left: .3in; right: .3in; bottom: .2in; border-top: 1.4px solid #4a5090; padding-top: 6px; font-size: 7.1pt; line-height: 1.33; color: #c9cbe6; }
.edge { background: #10153a; border: .035in solid #f2b134; color: #fff; display: flex; align-items: center; justify-content: center; gap: .16in; overflow: hidden; }
.edge .logo { font-size: 17pt; } .edge.end .logo { font-size: 13.5pt; text-align: center; line-height: 1.25; } .edge img { height: .4in; flex: none; }
'''


def img(n, style=''):
    return f'<img src="assets/{n}.png" alt="" style="{style}">'


FRONT = f'''<div class="face front"><img class="scene" src="assets/scene.png" alt="">
<div class="logo"><div class="a out">RIVER CITY</div><div class="b out">QUEST</div><div class="sub">The Tunnel Under Church Hill</div></div>
<div class="foot"><span>HOMEBREW GAME FOR THE SNES</span><span>1-2 PLAYERS</span></div></div>'''

BACK = f'''<div class="face back">
<h1>SOMETHING WOKE UP<br>UNDER CHURCH HILL.</h1>
<p class="lead">A cold fog is rolling off the James, and Richmond's gas lamps are going out. Grab your kayak paddle,
find four lost keystones, and face the legend in the old railroad tunnel.</p>
<div class="shots">{''.join(f'<div style="margin:0">{img("shot-" + n)}<div>{t}</div></div>' for n, t in SHOTS)}</div>
<div class="cols"><ul><li>Seven dungeons, full of puzzles</li><li>14 neighborhood challenges</li><li>Baseball, tennis, pinball and races</li></ul>
<ul><li>Bring a friend: player 2 is your dog!</li><li>Dozens of stories from local history</li><li>Three save slots, in English or Spanish</li></ul>
<div class="who">{img('dogsit', 'width:.46in')}{img('hero_down', 'width:.4in')}</div></div>
<div class="legal">Fan-made homebrew, based on the River City Quest web game. Not made, licensed or endorsed by Nintendo, or by the Richmond
places, teams and businesses shown. SNES and Super Nintendo are trademarks of Nintendo. Made by doodersrage with Claude, using PVSnesLib and SNESMOD (Mukunda Johnson). Lettering based on Press Start 2P (The Press Start 2P Project Authors, SIL OFL 1.1).</div></div>'''

KEYS = ''.join(img(n) for n in SPRITES[:2]), ''.join(img(n) for n in SPRITES[2:])


def long_edge():
    return (f'<div class="edge" style="width:7in;height:{DEPTH}in">{KEYS[0]}<div class="logo out"><span class="a">RIVER CITY</span> '
            f'<span class="b">QUEST</span></div>{KEYS[1]}</div>')


def end_edge():
    return (f'<div class="edge end" style="width:5in;height:{DEPTH}in">{img("vampire0", "height:.72in")}<div class="logo out">'
            f'<div class="a">RIVER CITY</div><div class="b">QUEST</div></div>{img("hero_down", "height:.78in")}</div>')


def doc(body, page):
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>River City Quest: Box Art</title><style>@page {{ size: {page}; margin: 0; }}'
            f'{CSS}</style></head><body>{body}</body></html>')


def chromium(*a):
    run(os.environ.get('CHROMIUM', 'chromium'), '--headless', '--disable-gpu', '--allow-file-access-from-files', '--hide-scrollbars',
        '--user-data-dir=' + os.path.join(work, 'chromium'), '--virtual-time-budget=5000', *a)


for name, body in (('front', FRONT), ('back', BACK)):
    f = os.path.join(work, name + '.html')
    with open(f, 'w') as h:
        h.write(doc(body, '7in 5in'))
    png = os.path.join(out, name + '.png')
    chromium('--window-size=672,480', '--force-device-scale-factor=3.125', '--screenshot=' + png, 'file://' + f)
    im = Image.open(png).convert('RGB')
    assert im.size == (2100, 1500), im.size
    im.save(png, optimize=True)


def cut(x, y, w, h, body):
    """a panel with cut marks just outside its corners (inches)"""
    m = ''
    for cx, sx in ((x, -1), (x + w, 1)):
        for cy, sy in ((y, -1), (y + h, 1)):
            hx = cx - .2 if sx < 0 else cx + .05
            vy = cy - .2 if sy < 0 else cy + .05
            m += (f'<i style="left:{hx}in;top:{cy}in;width:.15in;height:0;border-top:.6px solid #000"></i>'
                  f'<i style="left:{cx}in;top:{vy}in;width:0;height:.15in;border-left:.6px solid #000"></i>')
    return f'<div style="position:absolute;left:{x}in;top:{y}in">{body}</div>{m}'


def sheet(body, note):
    return (f'<section style="position:relative;width:11in;height:8.5in;overflow:hidden;break-after:page">{body}'
            f'<p style="position:absolute;left:.5in;bottom:.3in;font:8pt Noto Sans;color:#555">{note}</p></section>')


NOTE = 'River City Quest box art. Print at 100% (not "fit to page") and cut along the marks. '
body = ('<style>i { position: absolute; display: block; } section:last-child { break-after: auto !important; }</style>' +
        sheet(cut(2, 1.75, 7, 5, FRONT), NOTE + 'Front, 7 x 5 inches.') +
        sheet(cut(2, 1.75, 7, 5, BACK), NOTE + 'Back, 7 x 5 inches.') +
        sheet(''.join(cut(2, .55 + k * (DEPTH + .45), 7, DEPTH, long_edge()) for k in range(2)) +
              ''.join(cut(3, .55 + (k + 2) * (DEPTH + .45), 5, DEPTH, end_edge()) for k in range(2)),
              NOTE + f'Edges: top and bottom, 7 x {DEPTH} inches; ends, 5 x {DEPTH} inches. Measure your box first.'))
f = os.path.join(work, 'print.html')
with open(f, 'w') as h:
    h.write(doc(body, '11in 8.5in'))
pdf = os.path.join(out, 'RiverCityQuest-BoxArt.pdf')
chromium('--no-pdf-header-footer', '--print-to-pdf=' + pdf, 'file://' + f)
from pypdf import PdfReader, PdfWriter
w = PdfWriter(clone_from=PdfReader(pdf))
assert len(w.pages) == 3, len(w.pages)
w.add_metadata({'/Title': 'River City Quest: Box Art', '/Author': 'doodersrage'})
w.write(pdf)
print('box art made')
