#!/usr/bin/env python3
"""Stage 15c: small sprites for OBJ tiles 128-159 (eight 16x16 cells): the shelter dog (walking, two frames; digging;
sitting), Old Pompey the Jefferson Hotel alligator (48x16 over three cells, drawn in the cool enemy palette), and a
firefly (an 8x8 glow in the last cell). Side views face right; the ROM mirrors them.
sheet() returns a 128x16 RGBA image, cells left to right."""
from PIL import Image

K = (40, 24, 40)
DOG = {'k': K, 'D': (168, 104, 24), 'd': (200, 160, 104), 'l': (240, 216, 152), 'e': (24, 16, 32), 'n': (24, 16, 32),
       'r': (232, 48, 72), 'w': (248, 248, 248)}
GATOR = {'k': (24, 16, 32), 'G': (40, 120, 56), 'g': (104, 184, 80), 'y': (240, 144, 48), 'w': (240, 240, 232), 'D': (40, 24, 40)}
FLY = {'o': (240, 192, 72), 'y': (248, 240, 168), 'w': (248, 248, 248)}

DOG_WALK = [
    ["................",
     "................",
     "................",
     "................",
     ".........kk.kk..",
     "........kDDkDDk.",
     "........kddddDk.",
     ".k......kdedddkk",
     "kdk....kddddddnk",
     ".kdkkkkkdddlllk.",
     "..kdddddddlrrk..",
     "..kdddddddddk...",
     "..kdddddddddk...",
     "..kdkkdkkdkkdk..",
     "..kDk.kk.kk.kDk.",
     "..kk.........kk."],
    ["................",
     "................",
     "................",
     "................",
     ".........kk.kk..",
     "........kDDkDDk.",
     "........kddddDk.",
     "........kdedddkk",
     ".kk....kddddddnk",
     "kdkkkkkkdddlllk.",
     ".kdddddddddrrk..",
     "..kdddddddddk...",
     "..kdddddddddk...",
     "...kdkdkkdkdk...",
     "...kDkDk.kDkDk..",
     "...kk.kk..kk.kk."],
]
DOG_DIG = ["................",
           "................",
           "................",
           "................",
           "................",
           "................",
           ".k..............",
           "kdk.....kk.kk...",
           ".kdkkkkkDDkDDk..",
           "..kdddddddddDk..",
           "..kdddddddedddkk",
           "..kddddddddddddk",
           "..kdkkddkkdlllnk",
           ".kDk.kkDk.kkkkk.",
           "kDk...kDDk.Dk...",
           ".k.....kk.D.D..."]
DOG_SIT = ["................",
           "................",
           ".........kk.kk..",
           "........kDDkDDk.",
           "........kddddDk.",
           "........kdedddkk",
           "........kddddddnk"[:16],
           "........kdddlllk",
           ".......kddddrrk.",
           "......kdddddkk..",
           ".k...kddddddk...",
           "kdk..kdddddddk..",
           ".kdkkddddddddk..",
           "..kdddddkddddk..",
           "...kkkkDkkDDk...",
           ".......kkkkkk..."]
# 48x16: snout to the right, the tail to the left; ridges along the back
GATOR_ROWS = [
    "................................................",
    "................................................",
    "................................................",
    "................................................",
    "................................................",
    "...............k.k.k.k.k.k.k.k..................",
    "..........kkkkkGkGkGkGkGkGkGkGkkkk......kkk.....",
    "......kkkkGGGGGGGGGGGGGGGGGGGGGGGGkkkkkkGyGkk...",
    "..kkkkGGGGgGGgGGgGGgGGgGGgGGgGGgGGGGGGGGGGGGGkkk",
    ".kGGGGgggggggggggggggggggggggggggggggggggwkwkwkk",
    "..kkkkggggggggggggggggggggggggggggggggggggggggk.",
    "......kkkkggggggggggggggggggggggggggggkkkkkkkk..",
    "..........kkGkkkkkkkkkkkkkkkkkkkGkkk............",
    ".........kGGk.............kGGk.kGGk.............",
    ".........kkk...............kkk..kkk.............",
    "................................................",
]
FLY_ROWS = ["........", "...oo...", "..oyyo..", ".oywwyo.", ".oywwyo.", "..oyyo..", "...oo...", "........"]
# stage 15d: one of the curator's paintings, a little framed landscape (8x8, next to the firefly)
PAINT = {'k': (40, 24, 40), 'f': (240, 192, 72), 'F': (168, 104, 24), 's': (104, 104, 120), 'g': (88, 72, 104), 'r': (232, 48, 72), 'w': (248, 240, 168)}
PAINT_ROWS = ["kkkkkkkk", "kffffffk", "kfwwswfk", "kfssssFk", "kfgrggFk", "kfggggFk", "kFFFFFFk", "kkkkkkkk"]


def paint(rows, pal, w, h):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    for y, r in enumerate(rows):
        for x, ch in enumerate(r[:w]):
            if ch in pal: im.putpixel((x, y), pal[ch] + (255,))
    return im


def sheet():
    out = Image.new('RGBA', (128, 16), (0, 0, 0, 0))
    for i, f in enumerate(DOG_WALK + [DOG_DIG, DOG_SIT]):
        out.paste(paint(f, DOG, 16, 16), (i * 16, 0))
    out.paste(paint(GATOR_ROWS, GATOR, 48, 16), (64, 0))
    out.paste(paint(FLY_ROWS, FLY, 8, 8), (112, 0))
    out.paste(paint(PAINT_ROWS, PAINT, 8, 8), (120, 0))
    return out


if __name__ == '__main__':
    import sys
    im = sheet()
    bg = Image.new('RGBA', im.size, (110, 150, 120, 255)); bg.alpha_composite(im)
    bg.resize((im.width * 6, im.height * 6), Image.NEAREST).save(sys.argv[1] if len(sys.argv) > 1 else '/tmp/critters.png')
