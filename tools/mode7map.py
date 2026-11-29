#!/usr/bin/env python3
"""Stage 19: the Mode 7 bus ride. Draws Richmond from above (the bus map's 6x5 grid of stops, with streets, blocks,
parks and the James), the bus, and the perspective tables. Everything here is drawn by this script.
Usage: mode7map.py <data dir> [preview.png]

  ride.m70, ride.m71   the 128x128 map and its 256 tiles, interleaved the way Mode 7 wants them (16 KB each half)
  ride.pal             its colours (CGRAM 0-127; the sprites keep theirs)
  ridebus.chr, .pal    the bus, three 16x16 frames (right, up, down) in two rows of 8 tiles
  ride.hdm             the HDMA tables, one a step of the zoom: each scanline's scale (M7A and M7D read the same one)
"""
import sys, struct, random

OUT = sys.argv[1]
N = 1024
STEP, X0, Y0 = 160, 112, 112           # the stops' places on the map (src/ride.c has the same numbers)
LEVELS, YC = 24, 150                   # zoom steps; the screen line the camera's point is on (ride.c too)
EXIST = [(0, 0), (1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (1, 2), (2, 2), (3, 2), (4, 2), (5, 2),
         (0, 3), (1, 3), (2, 3), (3, 3), (4, 3), (1, 4), (2, 4), (3, 4), (4, 4)]

PAL = [(0, 0, 0)]
def col(r, g, b):
    c = (r & 0xF8, g & 0xF8, b & 0xF8)
    if c not in PAL: PAL.append(c)
    return PAL.index(c)
GRASS, GRASS2, GRASS3 = col(72, 136, 64), col(88, 152, 72), col(56, 120, 56)
WATER, WATER2, SHORE = col(48, 104, 168), col(96, 152, 208), col(216, 192, 136)
ROAD, LINE, KERB = col(96, 96, 104), col(232, 208, 96), col(168, 168, 160)
TREE, TREE2, SHADE = col(32, 88, 48), col(64, 136, 64), col(40, 64, 48)
WOOD, RAIL = col(136, 128, 120), col(216, 216, 208)
ROOFS = [(col(168, 80, 64), col(200, 112, 88)), (col(128, 128, 144), col(168, 168, 184)), (col(184, 152, 104), col(216, 184, 136))]
PIN, PIN2, WHITE, DARK = col(216, 48, 56), col(248, 112, 96), col(248, 248, 240), col(40, 32, 48)

px = [[GRASS] * N for _ in range(N)]
def rect(x0, y0, x1, y1, c):
    for y in range(max(0, y0), min(N, y1)):
        for x in range(max(0, x0), min(N, x1)): px[y][x] = c

# grass, the same 16x16 patch all over
for y in range(N):
    for x in range(N):
        k = ((x & 15) * 7 + (y & 15) * 13) % 37
        px[y][x] = GRASS2 if k == 0 else GRASS3 if k == 5 else GRASS

# the James, between the fourth and fifth rows of stops: its banks move in 4 px steps so their tiles repeat
rng = random.Random(7)
mid = Y0 + 3 * STEP + STEP // 2
top, off = [], 0
for c in range(64):
    d = rng.choice((-4, 0, 0, 4))
    if abs(off + d) > 20: d = -d
    top.append((off, d)); off += d
def bank(x):
    o, d = top[x >> 4]
    return o + d * (x & 15) // 16
for x in range(N):
    a, b = mid - 40 + bank(x), mid + 40 + bank(x)
    for y in range(a - 3, b + 3):
        px[y][x] = SHORE if y < a or y >= b else WATER2 if (y & 7) == 3 and ((x + (y & 8)) & 15) < 5 else WATER
def river(x0, x1, y0, y1):
    return y1 > mid - 72 and y0 < mid + 72

# blocks between the streets: roofs downtown, trees in the parks (16x16 each)
def building(x, y, k):
    d, l = ROOFS[k]
    rect(x + 3, y + 4, x + 16, y + 16, SHADE)
    rect(x + 1, y + 1, x + 14, y + 14, d)
    rect(x + 3, y + 3, x + 12, y + 7, l)
def tree(x, y):
    for j in range(14):
        for i in range(14):
            r = (i - 7) ** 2 + (j - 7) ** 2
            if r < 40: px[y + 1 + j][x + 1 + i] = TREE2 if (i - 5) ** 2 + (j - 5) ** 2 < 9 else TREE
for ty in range(64):
    for tx in range(64):
        x, y = tx * 16, ty * 16
        if river(x, x + 16, y, y + 16): continue
        c, r = round((x - X0) / STEP), round((y - Y0) / STEP)
        if not (-1 < (x - X0) / STEP + .5 < 6.5 and -1 < (y - Y0) / STEP + .5 < 5.5): dens, park = 10, 90
        elif r in (1, 2) and 2 <= c <= 4: dens, park = 70, 10
        elif r in (3, 4) or c == 0: dens, park = 20, 75
        else: dens, park = 45, 45
        if rng.randrange(100) > 62: continue
        if rng.randrange(dens + park) < dens: building(x, y, rng.randrange(3))
        else: tree(x, y)

# the streets: a line through every row and column of stops
def street(x0, y0, x1, y1, across):
    rect(x0, y0, x1, y1, KERB)
    if across:
        rect(x0, y0 + 2, x1, y1 - 2, ROAD)
        for x in range(x0, x1):
            if (x & 15) < 8:
                px[(y0 + y1) // 2 - 1][x] = LINE; px[(y0 + y1) // 2][x] = LINE
    else:
        rect(x0 + 2, y0, x1 - 2, y1, ROAD)
        for y in range(y0, y1):
            if (y & 15) < 8:
                px[y][(x0 + x1) // 2 - 1] = LINE; px[y][(x0 + x1) // 2] = LINE
xs, ys = [X0 + c * STEP for c in range(6)], [Y0 + r * STEP for r in range(5)]
for y in ys: street(xs[0] - 8, y - 8, xs[-1] + 8, y + 8, True)
for x in xs:
    street(x - 8, ys[0] - 8, x + 8, ys[-1] + 8, False)
    for y in range(mid - 72, mid + 72):     # its bridge over the river
        px[y][x - 8] = px[y][x - 7] = px[y][x + 6] = px[y][x + 7] = RAIL if y & 4 else WOOD
for y in ys:
    for x in xs: rect(x - 6, y - 6, x + 6, y + 6, ROAD)
# the stops
for c, r in EXIST:
    x, y = xs[c], ys[r]
    for j in range(-16, 16):
        for i in range(-16, 16):
            d = (2 * i + 1) ** 2 + (2 * j + 1) ** 2
            if d < 31 * 31: px[y + j][x + i] = DARK if d > 27 * 27 else WHITE if d > 21 * 21 else PIN if d > 9 * 9 else PIN2

# tiles: tile 0 is plain grass (past the map's edges)
tiles, order, tmap = {}, [], []
def tid(t):
    if t not in tiles:
        tiles[t] = len(order); order.append(t)
    return tiles[t]
tid(bytes([GRASS] * 64))
for ty in range(128):
    for tx in range(128):
        tmap.append(tid(bytes(px[ty * 8 + j][tx * 8 + i] for j in range(8) for i in range(8))))
print(f'{len(order)} of 256 tiles, {len(PAL)} of 128 colours')
if len(order) > 256 or len(PAL) > 128: sys.exit('too many')
chr_ = b''.join(order).ljust(256 * 64, b'\0')
inter = bytes(b for i in range(16384) for b in (tmap[i], chr_[i]))
open(f'{OUT}/ride.m70', 'wb').write(inter[:16384])
open(f'{OUT}/ride.m71', 'wb').write(inter[16384:])
bgr = lambda c: struct.pack('<H', c[0] >> 3 | c[1] >> 3 << 5 | c[2] >> 3 << 10)
open(f'{OUT}/ride.pal', 'wb').write(b''.join(map(bgr, PAL)).ljust(256, b'\0'))

# the bus from above, 4bpp sprites
BUSPAL = [(0, 0, 0), (24, 24, 40), (248, 248, 248), (40, 96, 184), (88, 152, 232), (248, 208, 72), (152, 200, 240), (208, 56, 48)] + [(0, 0, 0)] * 8
def busframe(kind):
    f = [[0] * 16 for _ in range(16)]
    for a in range(16):
        for b in range(3, 13):                       # a along the bus (15 the front), b across
            v = 1 if a in (0, 15) or b in (3, 12) else 3
            if v == 3 and b in (7, 8): v = 4
            if v == 3 and a in (4, 5, 8, 9) and b in (5, 10): v = 2
            if a in (12, 13) and 4 < b < 11: v = 6
            if a == 14 and b in (4, 5, 10, 11): v = 5
            if a == 1 and b in (4, 5, 10, 11): v = 7
            if kind == 0: f[b][a] = v
            elif kind == 1: f[15 - a][b] = v
            else: f[a][b] = v
    return f
def tile4(f, x, y):
    o = bytearray()
    for p in (0, 2):
        for j in range(8):
            for q in (p, p + 1): o.append(sum(((f[y + j][x + i] >> q) & 1) << (7 - i) for i in range(8)))
    return bytes(o)
fr = [busframe(k) for k in range(3)]
open(f'{OUT}/ridebus.chr', 'wb').write(b''.join(b''.join(tile4(f, x, y) for f in fr for x in (0, 8)).ljust(256, b'\0') for y in (0, 8)))
open(f'{OUT}/ridebus.pal', 'wb').write(b''.join(map(bgr, BUSPAL)))

# the perspective. A line's scale is z / (1 + q * (line - YC)): q = 0 is straight down; as q grows the lines above YC
# shrink away. With M7A = M7D = the scale and YC the line of the centre, that's a true tilted plane.
hdm = bytearray()
scales = []
for k in range(LEVELS):
    t = k / (LEVELS - 1); t = t * t * (3 - 2 * t)     # (eased)
    z, q = 0.5 + 0.9 * t, t / 210                     # (the horizon stays 60 lines above the screen)
    row = [max(1, min(0x7FFF, round(256 * z / (1 + q * (l - YC))))) for l in range(224)]
    scales.append(row)
    for a, n in ((0, 127), (127, 97)):
        hdm.append(0x80 | n)
        for v in row[a:a + n]: hdm += struct.pack('<H', v)
    hdm.append(0)
assert len(hdm) == LEVELS * 451
open(f'{OUT}/ride.hdm', 'wb').write(hdm)
print(f'HDMA tables: {len(hdm)} bytes, {LEVELS} of 451; scales at the far end: top {scales[-1][0] / 256:.2f}, bottom {scales[-1][-1] / 256:.2f}')

if len(sys.argv) > 2:
    from PIL import Image
    im = Image.new('RGB', (N // 2 + 10 + 256, N // 2), 'white')
    full = Image.new('RGB', (N, N)); full.putdata([PAL[v] for r in px for v in r])
    im.paste(full.resize((N // 2, N // 2)), (0, 0))
    v = Image.new('RGB', (256, 224)); cx, cy = xs[2], ys[2]
    for l in range(224):
        s = scales[-1][l] / 256
        for x in range(256):
            X, Y = int(cx + s * (x - 128)), int(cy + s * (l - YC))
            v.putpixel((x, l), PAL[px[Y][X]] if 0 <= X < N and 0 <= Y < N else PAL[GRASS])
    im.paste(v, (N // 2 + 10, 0)); im.save(sys.argv[2])
