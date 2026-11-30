#!/usr/bin/env python3
"""Pictures and the heading font for the manual, from the game's own data (needs Pillow and fontTools).
Usage: assets.py <out-dir>"""
import os, sys
from PIL import Image
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from preview import decode_tile


def data(name):
    with open(os.path.join(ROOT, 'data', name), 'rb') as f:
        return f.read()


def palette(name):
    p = data(name)
    cols = []
    for k in range(0, len(p), 2):
        v = p[k] | p[k + 1] << 8
        cols.append(tuple((v >> s & 31) * 255 // 31 for s in (0, 5, 10)) + (255,))
    return cols


def tiles(raw):
    return [decode_tile(raw[k:k + 32]) for k in range(0, len(raw), 32)]


def block(ts, first, pal, w=2, h=2, stride=16):
    """w x h tiles starting at tile `first`, the way a sprite reads them"""
    im = Image.new('RGBA', (w * 8, h * 8))
    for ty in range(h):
        for tx in range(w):
            for i, v in enumerate(ts[first + ty * stride + tx]):
                if v:
                    im.putpixel((tx * 8 + i % 8, ty * 8 + i // 8), pal[v])
    return im


def sprites(out):
    cp = palette('combat.pal')
    pal = {5: cp[0:16], 6: cp[16:32], 7: cp[32:48]}
    ims = {}
    it = tiles(data('items.chr'))
    for name, t, p in (('keg', 0, 7), ('hook', 2, 7), ('granite', 4, 7), ('iron', 6, 7), ('brick', 8, 7),
                       ('bronze', 10, 7), ('container', 12, 7), ('lantern', 14, 7), ('bug', 64, 7), ('key', 66, 7),
                       ('carkey', 68, 7), ('piece', 70, 7), ('can', 74, 7), ('ball', 76, 7), ('shoes', 78, 7),
                       ('bike', 96, 7), ('bottle', 98, 7), ('bib', 100, 7), ('oar', 106, 7), ('rod', 108, 7),
                       ('frog', 110, 6)):
        ims[name] = block(it, t, pal[p])
    en = tiles(data('enemy.chr'))
    for k, (name, p) in enumerate(zip(('rat', 'squirrel', 'goose', 'scooter', 'crab', 'bat', 'ghost'),
                                      (5, 5, 6, 5, 5, 6, 6))):
        t = k * 4 if k < 4 else 32 + (k - 4) * 4
        ims[name] = block(en, t, pal[p])
    cb = tiles(data('combat.chr'))
    for k, name in enumerate(('dog1', 'dog2', 'dogdig', 'dogsit')):
        ims[name] = block(cb, k * 2, pal[7])
    for k, name in enumerate(('heart', 'half', 'empty', 'coin')):
        ims[name] = block(cb, 96 + k, pal[7], 1, 1)
    tw = tiles(data('town.chr'))
    base = 384      # the town's tiles start here in OBJ memory (maps.h: townTile, VRAM_BOSS_OFS)
    for name, t in (('pigeon', 456), ('melon', 480), ('lure', 482), ('flag', 486), ('bang', 490), ('camera', 492)):
        if t - base + 17 < len(tw):
            ims[name] = block(tw, t - base, pal[7])
    hero = Image.open(os.path.join(ROOT, 'art', 'hero32.png')).convert('RGBA')
    for k, name in enumerate(('down', 'down1', 'down2', 'up', 'up1', 'up2', 'side', 'side1', 'side2',
                              'swingdown', 'swingup', 'swingside')):
        ims['hero_' + name] = hero.crop((k * 16, 0, k * 16 + 16, 32))
    for b, name in enumerate(('foreman', 'snapper', 'wraith', 'raven', 'bell', 'arum', 'vampire'), 1):
        ts, m, p = tiles(data(f'bossbg{b}.chr')), data(f'bossbg{b}.map'), palette(f'boss{b}.pal')
        for f in range(len(m) // 144):
            im = Image.new('RGBA', (96, 96))
            for i in range(144):
                t = m[f * 144 + i]
                if t:
                    for k, v in enumerate(ts[t - 1]):
                        if v:
                            im.putpixel((i % 12 * 8 + k % 8, i // 12 * 8 + k // 8), p[v])
            ims[f'{name}{f}'] = im.crop(im.getbbox())
    # the people: frame 0 is 16x32, its head (tiles 0, 1) and body (2, 3) side by side, a row of 4 tiles at a time
    for m, who, name in ((12, 'Archivist', 'archivist'), (10, 'Melon Vendor', 'vendor'), (18, 'Kayaker', 'kayaker'),
                         (5, 'Ballplayer', 'ballplayer'), (11, 'Runner', 'runner'), (22, 'Shelter Volunteer', 'shelter'),
                         (16, 'Carillon Caretaker', 'caretaker'), (23, 'River Historian', 'historian'),
                         (6, 'Curator', 'curator')):
        w = data(f'm{m}.wld')
        for k in range(w[704]):                        # (WLD_NNPC, WLD_NPCS, WLD_TOFS in maps.h)
            at = 766 + 2 * w[706 + 15 * k + 2]
            at = w[at] | w[at + 1] << 8
            if w[at:w.index(b'\0', at)].decode('latin1') == who:
                break
        else:
            raise SystemExit(f'{who} is not on map {m}')
        ts = tiles(data(f'm{m}.och')[k * 2304:k * 2304 + 256])
        p = palette(f'm{m}.opl')[k * 16:k * 16 + 16]
        im = Image.new('RGBA', (16, 32))
        im.paste(block(ts, 0, p, stride=4), (0, 0))
        im.paste(block(ts, 2, p, stride=4), (0, 16))
        ims['npc_' + name] = im
    for name, im in ims.items():
        im.save(os.path.join(out, name + '.png'))
    return ims


def font(out):
    """The game's letters (Press Start 2P, SIL OFL 1.1: see THIRD-PARTY-NOTICES.txt) as a font of another name, for the PDFs only: each lit pixel (colour 3, not its shadow) is a square."""
    raw = data('font.chr')
    px = 125
    glyphs, cmap, widths = {}, {}, {}
    order = ['.notdef']
    codes = list(range(32, 127))
    extra = dict(zip('áéíóúñü¿¡', range(106, 115)))

    def glyph(t):
        pen = TTGlyphPen(None)

        def lit(x, y):
            return (x < 8 and y < 8 and
                    (raw[t * 16 + y * 2] >> (7 - x) & 1) + 2 * (raw[t * 16 + y * 2 + 1] >> (7 - x) & 1) == LIT)

        def box(x0, y0, x1, y1):
            x0, x1, y0, y1 = x0 * px, x1 * px, (7 - y1) * px, (7 - y0) * px
            pen.moveTo((x0, y0)); pen.lineTo((x0, y1)); pen.lineTo((x1, y1)); pen.lineTo((x1, y0)); pen.closePath()
        # the rows, then the columns over them: rows alone only touch, and a hairline shows between them
        for across in (True, False):
            for j in range(8):
                run = None
                for i in range(9):
                    on = lit(i, j) if across else lit(j, i)
                    if on and run is None:
                        run = i
                    if not on and run is not None:
                        if across:
                            box(run, j, i, j + 1)
                        elif i - run > 1:
                            box(j, run, j + 1, i)
                        run = None
        return pen.glyph()
    # which of the colours is the letter itself: the one lit most in 'H'
    n = {}
    for y in range(8):
        a, b = raw[(ord("H") - 31) * 16 + y * 2], raw[(ord("H") - 31) * 16 + y * 2 + 1]
        for x in range(8):
            v = (a >> (7 - x) & 1) + 2 * (b >> (7 - x) & 1)
            n[v] = n.get(v, 0) + 1
    LIT = max((v for v in n if v > 1), key=lambda v: n[v])
    glyphs['.notdef'] = TTGlyphPen(None).glyph()
    widths['.notdef'] = (1000, 0)
    for c, t in [(c, c - 31) for c in codes] + [(ord(ch), t) for ch, t in extra.items()]:
        name = f'u{c:04X}'
        order.append(name)
        cmap[c] = name
        glyphs[name] = glyph(t)
        widths[name] = (1000, 0)
    cmap[0x2019] = cmap[ord("'")]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    g = fb.font['glyf']
    fb.setupHorizontalMetrics({k: (w, getattr(g[k], 'xMin', 0) or 0) for k, (w, _) in widths.items()})
    fb.setupHorizontalHeader(ascent=875, descent=-125)
    fb.setupNameTable({'familyName': 'RCQ Pixel', 'styleName': 'Regular'})
    fb.setupOS2(sTypoAscender=875, sTypoDescender=-125, usWinAscent=875, usWinDescent=125)
    fb.setupPost()
    fb.save(os.path.join(out, 'rcq.ttf'))


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    print(len(sprites(out)), 'pictures')
    font(out)
