#!/usr/bin/env python3
"""Stage 19: the Mode 7 bus ride. Draws Richmond from above (the bus map's 6x5 grid of stops, with streets, blocks,
parks and the James), the bus, and the perspective tables. Everything here is drawn by this script.
Usage: mode7map.py <data dir> [preview.png]

  ride.m70, ride.m71   the 128x128 map and its 256 tiles, interleaved the way Mode 7 wants them (16 KB each half)
  ride.pal             its colours by day, at dusk and at night (CGRAM 0-127; the sprites keep theirs)
  ridebus.chr, .pal    the bus, two 32x32 frames (right, up), each four 16x16 sprites side by side; and its colours,
                       then the name's
  ridefont.chr         the game's font (data/font.chr) as sprites, from the space on, for the stop's name
  ride.hdm             the HDMA tables, one a step of the zoom: each scanline's scale (M7A and M7D read the same one);
                       then the haze's, HAZE of them, from none to the most
"""
import sys, struct, random

OUT = sys.argv[1]
N = 1024
STEP, X0, Y0 = 160, 112, 112           # the stops' places on the map (src/ride.c has the same numbers)
HAZE, HAZEB = 8, 41                    # haze tables and their size (ride.c too)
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
STONE, STONE2, GOLD, GLASS, GLASS2, COPPER, TRACK = (col(208, 200, 184), col(160, 152, 144), col(232, 184, 64), col(144, 208, 216),
                                                    col(88, 160, 184), col(96, 168, 136), col(72, 72, 80))
PAL.append((104, 104, 121)); WIN = len(PAL) - 1     # windows: a colour of their own, lit at night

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
    for i in (4, 9): rect(x + i, y + 9, x + i + 2, y + 11, WIN)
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
        rect(x0, y0 + 3, x1, y1 - 3, ROAD)
        for x in range(x0, x1):
            if (x & 15) < 8:
                px[(y0 + y1) // 2 - 1][x] = LINE; px[(y0 + y1) // 2][x] = LINE
    else:
        rect(x0 + 3, y0, x1 - 3, y1, ROAD)
        for y in range(y0, y1):
            if (y & 15) < 8:
                px[y][(x0 + x1) // 2 - 1] = LINE; px[y][(x0 + x1) // 2] = LINE
xs, ys = [X0 + c * STEP for c in range(6)], [Y0 + r * STEP for r in range(5)]
for y in ys: street(xs[0] - 16, y - 16, xs[-1] + 16, y + 16, True)
for x in xs:
    street(x - 16, ys[0] - 16, x + 16, ys[-1] + 16, False)
    for y in range(mid - 72, mid + 72):     # its bridge over the river
        for i in (-16, -15, -14, 13, 14, 15): px[y][x + i] = RAIL if y & 4 else WOOD
for y in ys:
    for x in xs: rect(x - 13, y - 13, x + 13, y + 13, ROAD)
# landmarks, each by its stop (the corner's offset from it, on the tiles' 8 px grid)
def spot(c, r, dx, dy, w, h):
    x, y = X0 + c * STEP + dx, Y0 + r * STEP + dy
    rect(x - 8, y - 8, x + w + 8, y + h + 8, GRASS)
    return x, y
def oval(cx, cy, rx, ry, c):
    for y in range(cy - ry, cy + ry):
        for x in range(cx - rx, cx + rx):
            if ((x - cx + .5) / rx) ** 2 + ((y - cy + .5) / ry) ** 2 < 1: px[y][x] = c
def shadow(x, y, w, h): rect(x + 3, y + 3, x + w + 3, y + h + 3, SHADE)
x, y = spot(0, 0, 40, 40, 48, 32)                       # Richmond Raceway: the oval
oval(x + 24, y + 16, 24, 16, STONE2); oval(x + 24, y + 16, 22, 14, TRACK); oval(x + 24, y + 16, 12, 5, GRASS2)
rect(x + 23, y + 21, x + 25, y + 30, WHITE)
x, y = spot(2, 0, 40, 40, 40, 32)                       # Lewis Ginter: the glass conservatory
shadow(x, y + 8, 40, 20); rect(x, y + 8, x + 40, y + 28, GLASS); oval(x + 20, y + 16, 14, 14, GLASS2); oval(x + 19, y + 14, 8, 8, GLASS)
for i in range(4, 40, 8): rect(x + i, y + 8, x + i + 1, y + 28, WHITE)
x, y = spot(4, 1, 40, -64, 24, 32)                      # St. John's on Church Hill: white, with its steeple
shadow(x, y + 8, 24, 24); rect(x, y + 8, x + 24, y + 32, WHITE); rect(x + 2, y + 10, x + 22, y + 30, STONE)
rect(x + 11, y + 8, x + 13, y + 32, STONE2); rect(x + 8, y, x + 16, y + 12, WHITE); rect(x + 10, y + 2, x + 14, y + 10, COPPER)
x, y = spot(3, 2, 40, -72, 48, 32)                      # the Capitol: a long white roof and its portico
shadow(x, y, 48, 28); rect(x, y, x + 48, y + 24, WHITE); rect(x + 2, y + 2, x + 46, y + 11, STONE); rect(x + 2, y + 12, x + 46, y + 22, STONE2)
for i in range(8, 40, 6): rect(x + i, y + 24, x + i + 3, y + 30, WHITE)
x, y = spot(1, 3, 40, -64, 24, 24)                      # the Carillon: a tall tower
shadow(x + 4, y + 4, 24, 20); rect(x, y, x + 24, y + 24, STONE); rect(x + 4, y + 4, x + 20, y + 20, ROOFS[0][0]); rect(x + 9, y + 9, x + 15, y + 15, GOLD)
x, y = spot(2, 3, 40, -64, 32, 32)                      # Hollywood Cemetery's granite pyramid
for j in range(32):
    for i in range(32):
        a, b = i - 15.5, j - 15.5
        px[y + j][x + i] = STONE if abs(a) < -b else STONE2 if abs(a) < b else ROOFS[1][1] if a < 0 else ROOFS[1][0]
        if abs(abs(a) - abs(b)) < 1: px[y + j][x + i] = WHITE
x, y = X0 + 3 * STEP - 112, mid - 16                    # Belle Isle, between the bridges
oval(x + 32, y + 16, 34, 17, SHORE); oval(x + 32, y + 16, 31, 14, GRASS)
for i in (16, 32): tree(x + i, y + 8)

# the stops
for c, r in EXIST:
    x, y = xs[c], ys[r]
    rect(x - 24, y - 24, x + 24, y + 24, KERB)      # (the same paving round every stop, so they share tiles)
    for j in range(-24, 24):
        for i in range(-24, 24):
            d = (2 * i + 1) ** 2 + (2 * j + 1) ** 2
            if d < 45 * 45: px[y + j][x + i] = DARK if d > 41 * 41 else WHITE if d > 33 * 33 else PIN if d > 15 * 15 else PIN2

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
GLOW = {WIN: (248, 216, 96), WHITE: None, PIN: None, PIN2: None, LINE: None, GOLD: None}     # bright at night (None: as by day)
def dusk(k, c): return (min(248, c[0] * 95 // 100 + 24), c[1] * 76 // 100 + 8, c[2] * 62 // 100 + 16) if k != WIN else (248, 200, 104)
def night(k, c): return (GLOW[k] or c) if k in GLOW else (c[0] * 34 // 100, c[1] * 38 // 100, c[2] * 52 // 100 + 16)
pals = [PAL, [dusk(k, c) for k, c in enumerate(PAL)], [night(k, c) for k, c in enumerate(PAL)]]
open(f'{OUT}/ride.pal', 'wb').write(b''.join(b''.join(map(bgr, p)).ljust(256, b'\0') for p in pals))

# the bus from above, 4bpp sprites: 32x32, 30 long and 18 wide
BUSPAL = [(0, 0, 0), (24, 24, 40), (248, 248, 248), (40, 96, 184), (88, 152, 232), (248, 208, 72), (152, 200, 240), (208, 56, 48),
          (200, 208, 224), (24, 56, 120)] + [(0, 0, 0)] * 6
NAMEPAL = [(0, 0, 0), (0, 0, 0), (16, 16, 56), (248, 248, 248)] + [(0, 0, 0)] * 12
def busframe(kind):
    f = [[0] * 32 for _ in range(32)]
    for a in range(1, 31):
        for b in range(7, 25):                       # a along the bus (30 the front), b across
            edge = a in (1, 30) or b in (7, 24)
            if edge and a in (1, 30) and b in (7, 24): continue
            v = 1 if edge else 3
            if not edge:
                if b in (8, 23): v = 9               # its sides
                if 11 <= b <= 20 and 4 <= a <= 25: v = 2       # the white roof
                if 13 <= b <= 18 and (7 <= a <= 11 or 17 <= a <= 21): v = 8   # its vents
                if b in (15, 16) and 4 <= a <= 25 and v == 2: v = 4
                if a in (26, 27, 28) and 9 <= b <= 22: v = 6   # the windscreen
                if a == 29 and b in (9, 10, 21, 22): v = 5
                if a == 2 and b in (9, 10, 21, 22): v = 7
            if kind == 0: f[b][a] = v
            else: f[31 - a][b] = v
    return f
def tile4(f, x, y):
    o = bytearray()
    for p in (0, 2):
        for j in range(8):
            for q in (p, p + 1): o.append(sum(((f[y + j][x + i] >> q) & 1) << (7 - i) for i in range(8)))
    return bytes(o)
# a frame's four 16x16 quarters (top left, top right, bottom left, bottom right) are sprites side by side: the upper
# halves of all eight in the first row of 16 tiles, the lower halves in the second
quads = [(f, x, y) for f in (busframe(0), busframe(1)) for y in (0, 16) for x in (0, 16)]
open(f'{OUT}/ridebus.chr', 'wb').write(b''.join(tile4(f, x + a, y + b) for b in (0, 8) for f, x, y in quads for a in (0, 8)))
open(f'{OUT}/ridebus.pal', 'wb').write(b''.join(map(bgr, BUSPAL + NAMEPAL)))
font = open(f'{OUT}/font.chr', 'rb').read()
glyphs = bytearray()
for g in range(1, 96):          # tile 1 is the space; the font's colour 1 is the window behind the letters
    for y in range(8):
        a, b = font[g * 16 + y * 2], font[g * 16 + y * 2 + 1]
        glyphs += bytes((a & b, b))
    glyphs += bytes(16)
open(f'{OUT}/ridefont.chr', 'wb').write(glyphs)

# the perspective. A line's scale is z / (1 + q * (line - YC)): q = 0 is straight down; as q grows the lines above YC
# shrink away. With M7A = M7D = the scale and YC the line of the centre, that's a true tilted plane.
hdm = bytearray()
scales = []
for k in range(LEVELS):
    t = k / (LEVELS - 1); t = t * t * (3 - 2 * t)     # (eased)
    z, q = 0.5 + 0.7 * t, t / 210                     # (the horizon stays 60 lines above the screen)
    row = [max(1, min(0x7FFF, round(256 * z / (1 + q * (l - YC))))) for l in range(224)]
    scales.append(row)
    for a, n in ((0, 127), (127, 97)):
        hdm.append(0x80 | n)
        for v in row[a:a + n]: hdm += struct.pack('<H', v)
    hdm.append(0)
assert len(hdm) == LEVELS * 451
# the haze: COLDATA (all three colours at once), strongest at the top, gone by line 100, in 5-line bands
for k in range(HAZE):
    for b in range(19): hdm += bytes((5, 0xE0 | round(18 * k / (HAZE - 1) * (1 - b / 19) ** 1.5)))
    hdm += bytes((1, 0xE0, 0))
assert len(hdm) == LEVELS * 451 + HAZE * HAZEB
open(f'{OUT}/ride.hdm', 'wb').write(hdm)
print(f'HDMA tables: {len(hdm)} bytes, {LEVELS} of 451; scales at the far end: top {scales[-1][0] / 256:.2f}, bottom {scales[-1][-1] / 256:.2f}')

if len(sys.argv) > 2:
    from PIL import Image
    im = Image.new('RGB', (N // 2 + 10 + 256, N // 2), 'white')
    full = Image.new('RGB', (N, N)); full.putdata([PAL[v] for r in px for v in r])
    im.paste(full.resize((N // 2, N // 2)), (0, 0))
    out = Image.new('RGB', (N // 2 + 10 + 256, 3 * 230), 'white'); out.paste(im.crop((0, 0, N // 2, N // 2)), (0, 0))
    for n, (p, cx, cy) in enumerate(zip(pals, (xs[3], xs[2], xs[3]), (ys[2], ys[3], ys[2]))):
        v = Image.new('RGB', (256, 224))
        for l in range(224):
            s = scales[-1][l] / 256; hz = round(18 * (1 - (l // 5) / 19) ** 1.5) * 8 if l < 95 else 0
            for x in range(256):
                X, Y = int(cx + s * (x - 128)), int(cy + s * (l - YC))
                c = p[px[Y][X]] if 0 <= X < N and 0 <= Y < N else p[GRASS]
                v.putpixel((x, l), tuple(min(255, max(0, q + (hz if n < 2 else -hz))) for q in c))
        out.paste(v, (N // 2 + 10, n * 230))
    out.save(sys.argv[2])
