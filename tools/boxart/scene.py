#!/usr/bin/env python3
"""The front of the box, drawn pixel by pixel around the game's own sprites, all at one size.
Usage: scene.py <assets-dir> <out.png>   (the assets are made by tools/manual/assets.py)"""
import math, os, random, sys
from PIL import Image

W, H = 210, 150                    # 7 x 5 inches at 30 pixels an inch
A, OUT = sys.argv[1], sys.argv[2]
rnd = random.Random(231)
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


INK = C('0c0818')
LAND = 103                          # where the city meets the river
VX, VY = 156, 50                    # the Vampire's face, and the moon behind it

# the sky, stars and the moon
SKY = [C(h) for h in ('0a0a22', '12123a', '20184e', '3c1e66', '6c2868', 'a83e5c', 'dc6c4c', 'f8b058')]
for y in range(LAND):
    for x in range(W):
        put(x, y, ramp(x, y, (y / LAND) ** 1.3, SKY))
for _ in range(60):
    put(rnd.randrange(W), rnd.randrange(58), C(rnd.choice(('f8f8e8', 'a8a8d8', '6868a8'))))
MR = 37
for y in range(-MR - 12, MR + 13):
    for x in range(-MR - 12, MR + 13):
        d = math.hypot(x, y)
        X, Y = VX + x, VY - 5 + y
        if d <= MR:
            put(X, Y, ramp(X, Y, d / MR * .8 + (x + y) / 260, [C('fffce0'), C('f8ecb8'), C('e8c888'), C('d8a868')]))
        elif dith(X, Y, (1 - (d - MR) / 12) * .5):
            put(X, Y, C('b86878'))
for x, y, r in ((-25, -10, 4), (-20, 8, 3), (24, -14, 5), (27, 5, 3), (4, -30, 4)):
    for j in range(-r, r + 1):
        for i in range(-r, r + 1):
            if i * i + j * j <= r * r and (i - 1) ** 2 + (j - 1) ** 2 < r * r * 1.3 and dith(VX + x + i, VY - 5 + y + j, .7):
                put(VX + x + i, VY - 5 + y + j, C('d8b078'))

# the Vampire's cape: from the shoulders out over the city, its edge in points like a bat's wing
TIPS = [(-60, 8), (-40, 49), (-22, 57), (0, 60), (22, 57), (40, 49), (60, 8)]


def cape(x):
    """(top, bottom) of the cape at x from the middle, or None"""
    a = abs(x)
    if a > 58:
        return None
    top = 17 + 9 * (a / 18) ** 1.5 if a < 18 else 26 - (a - 18) * .28 - max(0, a - 40) * .16
    if a > 46:
        top -= (a - 46) * .35
    for (x0, y0), (x1, y1) in zip(TIPS, TIPS[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0)
            return top, y0 + (y1 - y0) * t - 11 * math.sin(math.pi * t) * (1 if a > 20 else 0)
    return None


for x in range(-60, 61):
    r = cape(x)
    if not r:
        continue
    for y in range(int(r[0]), int(r[1]) + 1):
        X, Y = VX + x, VY + y
        ribs = min(abs(x * 1.0 / (y - 8) - s) for s in (-1.9, -1.15, -.55, 0, .55, 1.15, 1.9)) if y > 9 else 1
        if y - r[0] < 1.2 or r[1] - y < 1.2:
            c = INK
        elif y - r[0] < 2.6:
            c = C('8850a0')
        elif ribs < .035:
            c = C('54306c')
        else:
            c = ramp(X, Y, (y - r[0]) / 34 + abs(x) / 160, [C('3c2058'), C('281640'), C('180e2c'), C('100820')])
        put(X, Y, c)

# the high collar, red inside
for s in (-1, 1):
    for y in range(0, 29):
        w0, w1 = 4 + y * .12, 23 - y * .62 if y > 4 else 17 + y
        for a in range(int(w0), int(w1) + 1):
            edge = a >= int(w1) - 1 or y == 0
            put(VX + s * a, VY - 1 + y, INK if edge else (C('54306c') if a >= int(w1) - 2 else ramp(VX + s * a, VY + y, y / 30 + (20 - a) / 60, [C('f04058'), C('c02040'), C('80142c'), C('500c20')])))
# the shirt and a ruby at the neck
for y in range(17, 34):
    for x in range(-(34 - y) // 2, (34 - y) // 2 + 1):
        put(VX + x, VY + y, C('e8e0ec') if abs(x) < (34 - y) // 2 - 1 else C('9088a8'))
for y, w in enumerate((1, 2, 3, 2, 1)):
    rect(VX - w, VY + 18 + y, VX + w + 1, VY + 19 + y, C('f03050') if y < 3 else C('a01838'))
    put(VX - w, VY + 18 + y, C('481020')); put(VX + w, VY + 18 + y, C('481020'))
put(VX - 1, VY + 19, C('ffc0c8'))


# the head: a long pale face under a widow's peak
def halfw(y):
    if y < -4:
        return 13.5 * math.sqrt(max(0, 1 - ((y + 4) / 17) ** 2))
    return 13.5 - max(0, y - 1) * .62 - max(0, y - 10) * .35


for s in (-1, 1):                       # pointed ears
    for k in range(9):
        for a in range(13, 18 - abs(k - 2) // 2):
            put(VX + s * a, VY - 5 + k - (a - 13), INK if a >= 17 - abs(k - 2) // 2 or k in (0, 8) else C('c0b4c8'))
for y in range(-21, 19):
    w = halfw(y)
    for x in range(-int(w + .5), int(w + .5) + 1):
        a = abs(x)
        X, Y = VX + x, VY + y
        hair = y < -13 + a * .15 or y < -6 - abs(a - 1) * 1.25 and a < 6 or (a > w - 2.6 and y < -2) or y < -9 and a > 8
        if a > w - .6:
            c = INK
        elif hair:
            c = C('5a4884') if (y < -13 and (x + 3 * y) % 9 == 0 and y > -19) else C('1a1230')
        else:
            t = (x + 13) / 34 + max(0, y) / 60
            c = ramp(X, Y, t, [C('fff8f4'), C('ece0e8'), C('ccbcd4'), C('9c8cb4')])
            if y > 2 and a > 6.5 + (12 - y) * .12 and y < 14:      # hollow cheeks
                c = ramp(X, Y, (a - 6) / 6, [c, C('a898bc'), C('8474a0')])
        put(X, Y, c)
for s in (-1, 1):
    for a in range(2, 11):              # brows, low in the middle
        yy = VY - 3 - (a - 2) // 3
        put(VX + s * a, yy, C('1a1230')); put(VX + s * a, yy - 1, C('1a1230'))
    for a in range(3, 10):              # the eyes, in deep sockets
        for k in range(-1, 4):
            put(VX + s * a, VY - 1 + k - (a - 3) // 4, C('3c2048'))
    for a in range(4, 9):
        for k in range(2 if a in (4, 8) else 3):
            put(VX + s * a, VY - 1 + k - (a - 3) // 4, C('ff2848') if k else C('ff7078'))
    put(VX + s * 6, VY, C('fff0a0')); put(VX + s * 6, VY - 1, C('fff0a0'))
    put(VX + s * 2, VY + 6, C('584868'))    # nostrils
for k in range(6):
    put(VX + 1, VY + k, C('a898bc'))
put(VX, VY + 7, C('8474a0')); put(VX + 1, VY + 7, C('8474a0'))
for a in range(-7, 8):                  # an open grin, and the fangs
    up = VY + 9 - abs(a) // 3
    dn = VY + 13 - abs(a) // 2
    for y in range(up, dn + 1):
        put(VX + a, y, C('58102c') if up < y < dn else C('b02048'))
for s in (-1, 1):
    for k in range(4):
        put(VX + s * 4, VY + 9 + k, C('ffffff'))
        if k < 2:
            put(VX + s * 3, VY + 9 + k, C('ffffff')); put(VX + s * 5, VY + 9 + k, C('d8d0e8'))
for a in (-2, -1, 0, 1, 2):
    put(VX + a, VY + 10, C('e8e0f0'))


# the city in front: towers, a steeple, the Capitol's columns and the Carillon
def tower(x, w, h, body, lit, p):
    rect(x, LAND - h, x + w, LAND, body)
    rect(x, LAND - h, x + w, LAND - h + 1, C('4c2c70'))
    for wy in range(LAND - h + 3, LAND - 2, 4):
        for wx in range(x + 2, x + w - 1, 3):
            if rnd.random() < p:
                put(wx, wy, lit); put(wx, wy + 1, lit)


x = 0
while x < W:
    w = rnd.randrange(8, 15)
    h = rnd.choice((14, 18, 22, 27, 32)) if x < 92 else rnd.choice((8, 11, 14))
    tower(x, w, h, C('2c1850'), C('e08850'), .25)
    if h > 24:
        rect(x + w // 2, LAND - h - 7, x + w // 2 + 1, LAND - h, C('2c1850'))
    x += w + rnd.choice((0, 1, 2))
x = -3
while x < W:
    w = rnd.randrange(7, 13)
    tower(x, w, rnd.choice((6, 8, 11, 14) if x < 92 else (4, 6, 8)), C('160c30'), C('f8cc60'), .42)
    x += w + rnd.choice((0, 0, 1))
for k in range(17):                     # St. John's
    rect(90 - k // 6, LAND - 31 + k, 91 + k // 6, LAND - 30 + k, C('120a28'))
rect(86, LAND - 14, 95, LAND, C('120a28')); rect(89, LAND - 10, 92, LAND - 6, C('f8cc60'))
rect(18, LAND - 40, 26, LAND, C('1c1038')); rect(17, LAND - 41, 27, LAND - 39, C('4c2c70'))      # the Carillon
rect(20, LAND - 45, 24, LAND - 41, C('1c1038')); rect(21, LAND - 49, 23, LAND - 45, C('1c1038'))
for k in (19, 21, 23):
    rect(k, LAND - 36, k + 1 + (k == 21), LAND - 30, C('f8cc60'))
for k in range(8):                      # the Capitol
    rect(62 - k * 2, LAND - 21 + k, 64 + k * 2, LAND - 20 + k, C('b8a8c0') if k < 7 else C('e8dce0'))
rect(49, LAND - 13, 77, LAND, C('3c2c58'))
for k in range(6):
    rect(50 + k * 5, LAND - 12, 52 + k * 5, LAND - 1, C('e8dce0')); rect(52 + k * 5, LAND - 12, 53 + k * 5, LAND - 1, C('8c7ca0'))
rect(47, LAND - 1, 79, LAND + 1, C('b8a8c0'))

# the James, with the sunset and the moon on it, and an arched bridge
BANK = 125
for y in range(LAND, H):
    for x in range(W):
        c = ramp(x, y, (y - LAND) / 24, [C('c85858'), C('74386c'), C('38285c'), C('1c1c48'), C('12143a')])
        if abs(x - VX) < 7 + (y - LAND) * .5 + 3 * math.sin(y * 1.9) and (y + (x // 5)) % 3 == 0:
            c = C('f8dca0')
        elif (y * 7 + x * 3 + int(5 * math.sin(x / 9))) % 37 < 4 and y % 2:
            c = C('e08870') if y < LAND + 10 else C('5c5ca0')
        put(x, y, c)
for x in range(96, W):
    put(x, 109, C('c8a890')); put(x, 110, C('8c6c70'))
    u = (x - 96) % 19 - 9
    for y in range(111, 120):
        if (u / 8.0) ** 2 + ((y - 120) / 7.5) ** 2 > 1:
            put(x, y, C('5c4460') if (x + y) % 5 else C('483450'))

# the near bank: grass, then rocks
def bank(x):
    return int(BANK - 4 + 5 * math.sin(x / 31 + 2.2) + 1.3 * math.sin(x / 6) + max(0, x - 118) * .13)


for x in range(W):
    b = bank(x)
    for y in range(b, H):
        d = y - b
        put(x, y, C('88b858') if d == 0 else C('4c8848') if d < 3 else ramp(x, y, d / 22, [C('34683c'), C('204830'), C('142c28'), C('0c1a20')]))
for _ in range(240):
    x = rnd.randrange(W)
    y = bank(x) + rnd.randrange(3, 26)
    put(x, y, C('4c8848')); put(x, y - 1, C('70a854'))
for cx, cy, r in ((121, 130, 7), (133, 134, 5), (108, 135, 4), (193, 139, 8), (205, 137, 6)):
    for y in range(-r, r + 1):
        for x in range(-r - 2, r + 3):
            q = (x / (r + 2)) ** 2 + (y / (r * .72)) ** 2
            if q <= 1:
                put(cx + x, cy + y, INK if q > .84 else ramp(cx + x, cy + y, (x + y * 1.6) / (3.4 * r) + .45, [C('c8c4d0'), C('8c88a0'), C('5c5878'), C('3c3858')]))


def lamp(x, base):
    for j in range(-19, 20):
        for i in range(-19, 20):
            d = math.hypot(i, j)
            if 5 < d < 19 and dith(x + i, base - 34 + j, (1 - d / 19) * .6):
                put(x + i, base - 34 + j, C('f8c050'))
    rect(x - 1, base - 29, x + 1, base, INK); rect(x, base - 29, x + 1, base, C('484c68'))
    rect(x - 3, base - 2, x + 3, base, INK); rect(x - 4, base - 39, x + 4, base - 29, INK)
    rect(x - 3, base - 38, x + 3, base - 30, C('f8e890')); rect(x - 1, base - 36, x + 1, base - 31, C('ffffff'))
    rect(x - 5, base - 41, x + 5, base - 39, INK); rect(x - 2, base - 43, x + 2, base - 41, INK)


lamp(13, 136)

# the fog coming off the river
for y in range(94, 126):
    for x in range(W):
        v = .5 * math.exp(-((y - 111 - 3 * math.sin(x / 15)) / 4.5) ** 2) + .4 * math.exp(-((y - 102 - 2 * math.sin(x / 11 + 1)) / 3) ** 2)
        if y < bank(x) and dith(x, y, v * (.5 + .5 * math.sin(x / 23 + y / 7))):
            put(x, y, C('b8c4dc'))

# bats, the raven and a ghost
for x, y, f in ((70, 68, 1), (103, 78, 0), (189, 8, 0), (194, 33, 1)):
    paste('bat', x, y, f)
paste('raven1', 110, 107, True)
paste('ghost', 184, 111)
paste('crab', 159, 123)

# the hero and the dog, looking up at it
hx, hy = 62, 104
for x in range(-10, 11):
    for y in range(-2, 3):
        if x * x / 100 + y * y / 6 < 1:
            put(hx + 8 + x, hy + 31 + y, C('0c1a20'))
for j in range(26):                     # the kayak paddle, held high
    x, y = hx + 15 + j // 4, hy + 22 - j
    put(x - 1, y, INK); put(x, y, C('e8bc78')); put(x + 1, y, C('946030')); put(x + 2, y, INK)
for j, w in enumerate((1, 2, 3, 3, 3, 3, 3, 3, 2, 1)):
    x, y = hx + 21 + j // 4, hy - 4 - j
    rect(x - w - 1, y, x + w + 2, y + 1, INK)
    rect(x - w, y, x + w + 1, y + 1, C('f8e0a8')); put(x + w, y, C('c89858'))
paste('hero_swingup', hx, hy)
paste('dog1', hx - 24, hy + 16)
im.convert('RGB').resize((W * 10, H * 10), Image.NEAREST).save(OUT)
