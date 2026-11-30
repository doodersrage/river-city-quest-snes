#!/usr/bin/env python3
"""The manual's cover picture, drawn pixel by pixel around the game's own sprites, all at one size.
Usage: cover.py <assets-dir> <out.png> [story]   (story: the tunnel before anyone gets there, for the story's page)"""
import math, os, random, sys
from PIL import Image

W, H = 150, 210                    # 5 x 7 inches at 30 pixels an inch
A, OUT = sys.argv[1], sys.argv[2]
STORY = len(sys.argv) > 3
rnd = random.Random(1925)
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
im = Image.new('RGBA', (W, H))
px = im.load()


def C(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        px[x, y] = c


def rect(x0, y0, x1, y1, c):
    for y in range(y0, y1):
        for x in range(x0, x1):
            put(x, y, c)


def dith(x, y, v):
    """v from 0 to 1: on for that share of the pixels, in an ordered pattern"""
    return v * 16 > BAYER[y & 3][x & 3] + .5


def ramp(x, y, t, cols):
    t = max(0, min(.9999, t)) * (len(cols) - 1)
    k = int(t)
    return cols[k + 1] if dith(x, y, t - k) else cols[k]


def paste(name, x, y, flip=False):
    s = Image.open(os.path.join(A, name + '.png')).convert('RGBA')
    if flip:
        s = s.transpose(Image.FLIP_LEFT_RIGHT)
    im.paste(s, (x, y), s)
    return s.size


# the sky
SKY = [C(h) for h in ('0c0c24', '14143a', '241a54', '46206a', '7a2c6a', 'b4485a', 'e88048', 'f8b860')]
HORIZON = 112
for y in range(HORIZON):
    for x in range(W):
        put(x, y, ramp(x, y, (y / HORIZON) ** 1.25, SKY))
for _ in range(46):
    put(rnd.randrange(W), rnd.randrange(64), C(rnd.choice(('f8f8e8', 'a8a8d8', '6868a8'))))
# the moon
for y in range(-11, 12):
    for x in range(-11, 12):
        if x * x + y * y <= 118:
            put(126 + x, 66 + y, C('f8f0c8') if (x + 4) ** 2 + (y + 3) ** 2 < 96 else C('d8c898'))
for x, y, r in ((122, 62, 2), (129, 69, 2), (127, 59, 1)):
    for j in range(-r, r + 1):
        for i in range(-r, r + 1):
            if i * i + j * j <= r * r:
                put(x + i, y + j, C('d8c898'))

# the skyline, two rows of it
def towers(base, hs, body, win, p):
    x = 0
    while x < W:
        w = rnd.randrange(8, 17)
        h = rnd.choice(hs)
        rect(x, base - h, x + w, base, body)
        if rnd.random() < .35:
            rect(x + w // 2, base - h - 6, x + w // 2 + 1, base - h, body)
        for wy in range(base - h + 3, base - 2, 4):
            for wx in range(x + 2, x + w - 2, 3):
                if rnd.random() < p:
                    put(wx, wy, win)
        x += w + rnd.choice((0, 0, 1, 2))


towers(HORIZON, (18, 24, 30, 36, 42), C('3a1c54'), C('d87850'), .2)
towers(HORIZON, (10, 14, 18, 24), C('1c1238'), C('f8c858'), .32)
# St. John's: a steeple on the hill
rect(17, 88, 25, 112, C('120c26'))
for k in range(16):
    rect(21 - k // 5, 72 + k, 22 + k // 5, 73 + k, C('120c26'))
rect(20, 95, 22, 99, C('f8c858'))

# Church Hill, with the tunnel in it
def top(x):
    return int(108 - 13 * math.exp(-((x - 75) / 44) ** 2) + 1.4 * math.sin(x / 5))


CX, SPR, R = 75, 146, 30           # the arch: centre, where it springs from, its radius
FLOOR = 178
BR = [C('7a3430'), C('8e4034'), C('a04c3a'), C('6a2c2c')]
for x in range(W):
    for y in range(top(x), H):
        d = y - top(x)
        put(x, y, C('16301e') if d < 2 else ramp(x, y, d / 60, [C('2c5a34'), C('204628'), C('142c20'), C('0c1c1a')]))
for _ in range(330):
    x, y = rnd.randrange(W), rnd.randrange(100, FLOOR)
    if y > top(x) + 3:
        put(x, y, C('3c7040')); put(x, y - 1, C('58904c'))
# the brick face round it
for y in range(104, FLOOR):
    for x in range(CX - 48, CX + 49):
        if y < 112 and not (abs(x - CX) < 40 + (y - 104)):
            continue
        row = y // 4
        mortar = y % 4 == 3 or (x + (row & 1) * 4) % 8 == 7
        shade = abs(x - CX) / 48
        c = C('3a1c22') if mortar else BR[(row * 7 + (x + (row & 1) * 4) // 8 * 3) % 4]
        if not mortar and dith(x, y, shade * .55 + (y - 104) / 260):
            c = C('54242a')
        put(x, y, c)
rect(CX - 50, 109, CX + 51, 113, C('b0a89c')); rect(CX - 50, 113, CX + 51, 114, C('5c5660')); rect(CX - 50, 109, CX + 51, 110, C('dcd4c0'))
# the stone ring, then the dark
for y in range(SPR - R - 8, FLOOR):
    for x in range(CX - R - 8, CX + R + 9):
        dx, dy = x - CX, y - SPR
        d = math.hypot(dx, dy) if dy < 0 else abs(dx)
        if d <= R:
            glow = max(0, 1 - math.hypot(dx, (y - 150) * .9) / 34)
            put(x, y, ramp(x, y, glow * .95, [C('06040e'), C('12081e'), C('2a0c2e'), C('541434'), C('8a1c34')]))
        elif d <= R + 6:
            a = math.degrees(math.atan2(-dy, dx)) if dy < 0 else 0
            joint = (int(a) % 15 < 2) if dy < 0 else (y % 8 == 0)
            put(x, y, C('3c3848') if joint or d > R + 5.2 or d < R + .9 else (C('b8b0a8') if d > R + 3.2 else C('8c8690')))
for y in range(SPR - R - 11, SPR - R + 3):          # the keystone
    k = 4 + (SPR - R + 3 - y) // 5
    rect(CX - k, y, CX + k + 1, y + 1, C('e0c060') if y % 14 else C('a07828'))
    put(CX - k, y, C('6c4818')); put(CX + k, y, C('6c4818'))

# the ground, and the rails out of the tunnel
for y in range(FLOOR, H):
    for x in range(W):
        put(x, y, ramp(x, y, (y - FLOOR) / 40, [C('3c3440'), C('2c2836'), C('1c1a2a')]))
for _ in range(150):
    put(rnd.randrange(W), rnd.randrange(FLOOR, H), C(rnd.choice(('5c5460', '4c4654', '16141f'))))
y, k = 160, 0
while y < H:
    t = (y - 156) / (H - 156)
    hw = int(9 + 27 * t)
    for j in range(1 + int(3 * t)):
        for x in range(CX - hw, CX + hw + 1):
            put(x, y + j, C('6c4630') if j == 0 else C('40281f'))
    y += 4 + int(5 * t)
for y in range(156, H):
    t = (y - 156) / (H - 156)
    for s in (-1, 1):
        x = int(CX + s * (6 + 20 * t))
        rect(x, y, x + 1 + int(2 * t), y + 1, C('b8c0d0'))
        put(x + 1 + int(2 * t), y, C('485068'))

# gas lamps: one lit, one the fog has put out
def lamp(x, base, lit):
    if lit:
        for j in range(-20, 21):
            for i in range(-20, 21):
                d = math.hypot(i, j)
                if 5 < d < 20 and dith(x + i, base - 41 + j, (1 - d / 20) * .55) and 0 <= x + i < W:
                    put(x + i, base - 41 + j, C('f8c050'))
    rect(x - 1, base - 36, x + 1, base, C('101018')); rect(x, base - 36, x + 1, base, C('404458'))
    rect(x - 3, base - 2, x + 3, base, C('101018')); rect(x - 5, base - 33, x + 5, base - 32, C('101018'))
    rect(x - 4, base - 46, x + 4, base - 36, C('101018'))
    rect(x - 3, base - 45, x + 3, base - 37, C('f8e890') if lit else C('343c54'))
    if lit:
        rect(x - 1, base - 43, x + 1, base - 38, C('ffffff'))
    rect(x - 5, base - 48, x + 5, base - 46, C('101018')); rect(x - 2, base - 50, x + 2, base - 48, C('101018'))


lamp(14, 190, not STORY)
lamp(136, 190, False)

# who's here
if STORY:
    for s in (-1, 1):                  # only its eyes
        for i, n in enumerate((4, 5, 3)):
            for x in range(n):
                put(CX + s * (4 + x), 139 + i - (x > 2), C('ff3048') if i < 2 else C('a01838'))
else:
    vw = Image.open(os.path.join(A, 'vampire0.png')).width
    paste('vampire0', CX - vw // 2, 127)
for x, y, f in () if STORY else ((46, 92, 0), (93, 98, 1), (110, 88, 0), (62, 118, 1)):
    paste('bat', x, y, f)

# the fog off the river, in bands
for y in range(138, 200):
    for x in range(W):
        v = .42 * math.exp(-((y - 168 - 4 * math.sin(x / 13)) / 7) ** 2) + .25 * math.exp(-((y - 150 - 5 * math.sin(x / 17 + 2)) / 5) ** 2)
        v *= .55 + .45 * math.sin(x / 21 + y / 9)
        if abs(x - CX) < 12 and y < 160:
            v *= .25
        if dith(x, y, v):
            put(x, y, C('a8b8d0'))

# the hero, from behind, paddle up; the dog beside them
hx, hy = CX - 8, 163
if STORY:
    im.convert('RGB').crop((0, 88, W, 198)).resize((W * 8, 110 * 8), Image.NEAREST).save(OUT)
    sys.exit()
for j in range(26):                # the kayak paddle
    x = hx + 15 + j // 5
    y = hy + 22 - j
    put(x, y, C('e0b070')); put(x + 1, y, C('8c5828')); put(x - 1, y, C('201018'))
for j in range(10):
    w = (1, 2, 3, 3, 3, 3, 3, 2, 2, 1)[j]
    x, y = hx + 20 + j // 5, hy - 4 - j
    rect(x - w - 1, y, x + w + 2, y + 1, C('201018'))
    rect(x - w, y, x + w + 1, y + 1, C('f0d8a0')); put(x + w, y, C('c09050'))
for x in range(-9, 10):
    for y in range(-2, 3):
        if x * x / 81 + y * y / 6 < 1:
            put(hx + 8 + x, hy + 31 + y, C('0c0a16'))
paste('hero_up', hx, hy)
paste('dogsit', hx - 24, hy + 17)
im = im.convert('RGB')
im.resize((W * 8, H * 8), Image.NEAREST).save(OUT)
