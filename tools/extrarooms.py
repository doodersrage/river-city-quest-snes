#!/usr/bin/env python3
"""Rooms only the SNES game has (stage 23 on), added after the web game's maps, which stay as they are.

snesconv.py makes the first 79 maps from the web game's export; this adds maps 79 on, drawn and laid out here, in the
same format (it uses snesconv's own converters). It writes data/m79.* and so on, data/water.*, src/extrarooms.asm and
src/extrarooms.h, and adds the rooms to the tables in maps.h and the list in src/maploader.c. It can be run again at
any time: the tables are cut back to 79 first. Run it after snesconv.py, which writes those two files afresh.
Usage: extrarooms.py [preview.png]"""
import os, re, sys, struct, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import snesconv as sc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 79          # SV_MAPS in src/game.h: never changes
C = 32             # pixels a cell

# ---------- the Pump Hall ----------
# # wall  . floor  r railing  D dock, where the raft's ends meet the floor (its gate's shut while the water's low)
# m machinery  B basin floor  R raft (on the basin floor, and walked over, while the water's low)
# S steps down  V valve  s sign  p brass plate (in the basin)  E the way out
PUMP_HALL = ['################',
             '#......s.......#',
             '#..............#',
             '#rrrrrrrDrrrrrr#',
             '#mmmBBBBRBBBmmm#',
             '#mmmBBBBRBBBmmm#',
             '#mmmBBBBRBpBmmm#',
             '#mmmBBBBRBBBmmm#',
             '#mmmBBBBRBBBmmm#',
             '#rrrrSrrDrrrrrr#',
             '#..............#',
             '#.V.s..........#',
             '#..............#',
             '#######EE#######']
BX, BY, BW, BH = 4, 4, 8, 5     # the basin in cells (8 wide: BG2's map repeats every 256 px)
RAFT, VALVE = 8, (2, 11)
READS = [(7, 1, 'North Ledge', ['You crossed on the raft! Go back, lower the water and look for the plate on the basin floor.'],
          'Repisa norte', ['¡Has cruzado en la balsa! Vuelve, baja el agua y busca la placa en el fondo.']),
         (4, 11, 'Pump Hall', ['Turn the valve with A. High water lifts the raft. Low water clears the basin floor.'],
          'Sala de bombas', ['Gira la válvula con A. El agua alta sube la balsa. El agua baja despeja el fondo.']),
         (10, 6, 'Brass Plate', ['The floor of the basin. All of this was under water.'],
          'Placa de latón', ['El fondo del estanque. Todo esto estaba bajo el agua.'])]
SOLID = set('#rmDVsp')          # with the water low; high, the basin is (but not the raft), and the docks aren't
DOCKS = [(8, 3), (8, 9)]

INK, MORTAR = (40, 32, 48), (72, 56, 64)
BRICK = [(144, 72, 64), (160, 88, 72), (128, 64, 64)]
STONE = [(152, 144, 136), (168, 160, 152), (136, 128, 128)]
BASIN = [(104, 120, 120), (112, 128, 128), (88, 104, 112)]
IRON, IRON2, IRON3, BRASS, BRASS2, RED, RED2 = (64, 72, 88), (96, 104, 120), (136, 144, 160), (200, 152, 64), (240, 208, 112), (184, 48, 48), (232, 96, 80)
WOOD, WOOD2, WOOD3 = (152, 104, 64), (184, 136, 88), (104, 64, 48)


def draw_room(grid, high):
    """The room as it looks with the water low, or high (only the raft and the valve differ: the water's on BG2)."""
    w, h = len(grid[0]), len(grid)
    im = Image.new('RGB', (w * C, h * C))
    d = ImageDraw.Draw(im)

    def box(x, y, x1, y1, c): d.rectangle((x, y, x1 - 1, y1 - 1), fill=c)

    def slabs(x, y, cols, edge, k):
        box(x, y, x + C, y + C, cols[k % 2])
        for a, b in ((0, 0), (16, 0), (0, 16), (16, 16)):
            c = cols[(a // 16 + b // 16 + k) % 2]
            box(x + a, y + b, x + a + 16, y + b + 16, c)
            d.line((x + a, y + b + 15, x + a + 15, y + b + 15), fill=edge)
            d.line((x + a + 15, y + b, x + a + 15, y + b + 15), fill=edge)
    for cy, row in enumerate(grid):
        for cx, ch in enumerate(row):
            x, y = cx * C, cy * C
            k = (cx * 5 + cy * 3) % 4
            if ch in '.DEsVr': slabs(x, y, STONE, STONE[2], 0)
            if ch in 'BRp': slabs(x, y, BASIN, BASIN[2], 0)
            if ch == '#':
                box(x, y, x + C, y + C, MORTAR)
                for r in range(4):
                    for b in range(-1, 3):
                        bx = x + b * 16 + (8 if r & 1 else 0)
                        x0, x1 = max(x, bx), min(x + C, bx + 15)
                        if x1 > x0: box(x0, y + r * 8, x1, y + r * 8 + 7, BRICK[(b + r) % 3])
                if 0 < cx < w - 1 and cy == 0 and cx % 3 == 1:   # a pointed window
                    d.polygon((x + 6, y + 30, x + 6, y + 14, x + 16, y + 2, x + 26, y + 14, x + 26, y + 30), fill=STONE[1])
                    d.polygon((x + 9, y + 28, x + 9, y + 15, x + 16, y + 7, x + 23, y + 15, x + 23, y + 28), fill=(88, 136, 184))
                    d.line((x + 16, y + 7, x + 16, y + 28), fill=STONE[1]); d.line((x + 9, y + 18, x + 23, y + 18), fill=STONE[1])
            elif ch == 'r':      # an iron rail along the basin
                top = y + (10 if cy < BY else 6)
                for px in range(4, C, 8): box(x + px, top, x + px + 3, top + 16, IRON)
                box(x, top, x + C, top + 3, IRON3); box(x, top + 3, x + C, top + 4, INK)
                box(x, top + 14, x + C, top + 16, IRON2)
            elif ch == 'D':
                box(x + 2, y + (24 if cy < BY else 0), x + 30, y + (32 if cy < BY else 8), BRASS); box(x + 4, y + (26 if cy < BY else 2), x + 28, y + (30 if cy < BY else 6), WOOD)
                if not high:     # the gate
                    top = y + (6 if cy < BY else 10)
                    box(x, top, x + C, top + 14, RED)
                    for px in range(-8, C, 16): d.polygon((x + max(0, px), top + 13, x + max(0, px + 8), top + 13, x + min(31, px + 16), top, x + min(31, px + 8), top), fill=BRASS2)
                    box(x, top, x + C, top + 2, INK); box(x, top + 12, x + C, top + 14, INK)
            elif ch == 'S':      # steps down into the basin
                for s in range(4):
                    box(x, y + s * 8, x + C, y + s * 8 + 8, (BASIN[0], BASIN[1], STONE[2], STONE[0])[s])
                    box(x, y + s * 8 + 6, x + C, y + s * 8 + 8, INK if s == 0 else BASIN[2])
            elif ch == 'm':      # pumps: riveted iron with a brass band
                box(x, y, x + C, y + C, IRON)
                box(x + 2, y + 2, x + 30, y + 30, IRON2); box(x + 5, y + 4, x + 12, y + 28, IRON3)
                box(x + 2, y + 13, x + 30, y + 19, BRASS); box(x + 2, y + 13, x + 30, y + 15, BRASS2)
                for a in (4, 26):
                    for b in (4, 26): box(x + a, y + b, x + a + 2, y + b + 2, INK)
            elif ch == 'R':
                if high:
                    box(x, y, x + C, y + C, WOOD3)
                    for b in range(4): box(x + 1, y + b * 8, x + 31, y + b * 8 + 7, WOOD2 if b % 2 else WOOD)
                    for a in (4, 26): box(x + a, y, x + a + 2, y + C, WOOD3)
                else:            # down on the basin floor, out of reach
                    box(x + 3, y, x + 31, y + C, BASIN[2])
                    for b in range(4): box(x + 2, y + b * 8, x + 28, y + b * 8 + 7, WOOD3 if b % 2 else (120, 80, 64))
            elif ch == 'V':      # the valve wheel, turned a quarter when the water's high
                box(x + 13, y + 16, x + 19, y + 31, IRON2); box(x + 9, y + 27, x + 23, y + 31, IRON)
                d.ellipse((x + 4, y + 1, x + 27, y + 24), fill=RED, outline=INK); d.ellipse((x + 8, y + 5, x + 23, y + 20), fill=STONE[0], outline=INK)
                if high: d.line((x + 6, y + 12, x + 25, y + 12), fill=RED2, width=3); d.line((x + 15, y + 3, x + 15, y + 22), fill=RED2, width=3)
                else: d.line((x + 8, y + 5, x + 23, y + 20), fill=RED2, width=3); d.line((x + 23, y + 5, x + 8, y + 20), fill=RED2, width=3)
                d.ellipse((x + 12, y + 9, x + 19, y + 16), fill=BRASS2, outline=INK)
            elif ch == 's':
                box(x + 14, y + 18, x + 18, y + 31, WOOD3); box(x + 3, y + 5, x + 29, y + 20, WOOD3); box(x + 5, y + 7, x + 27, y + 18, WOOD2)
                for b in (9, 12, 15): box(x + 8, y + b, x + 24, y + b + 1, INK)
            elif ch == 'p':
                box(x + 6, y + 9, x + 26, y + 23, INK); box(x + 7, y + 10, x + 25, y + 22, BRASS); box(x + 9, y + 12, x + 23, y + 20, BRASS2)
                for b in (14, 17): box(x + 11, y + b, x + 21, y + b + 1, WOOD3)
            elif ch == 'E':
                box(x, y, x + C, y + C, INK); box(x, y, x + C, y + 6, STONE[0])
    # shadows: under the top wall, and inside the basin's near edges
    for cy, row in enumerate(grid):
        for cx, ch in enumerate(row):
            x, y = cx * C, cy * C
            if cy and grid[cy - 1][cx] == '#' and ch in '.s': box(x, y, x + C, y + 4, STONE[2])
            if ch in 'Bp' and grid[cy - 1][cx] in 'rD': box(x, y, x + C, y + 8, (64, 80, 88))
    return im


def water():
    """BG2's water, 4bpp in palette 7: a 32x32 patch that repeats (16 tiles), then a tile of foam for its moving edge."""
    n, rows = 32, []
    for y in range(n):
        row = []
        for x in range(n):
            v = 1
            a = (x + (6 if (y // 8) & 1 else 0)) % 16
            if y % 8 == 3 and a < 7: v = 2
            if y % 8 == 4 and 2 <= a < 6: v = 3
            if y % 8 == 2 and 1 <= a < 4: v = 3
            row.append(v)
        rows.append(row)
    out = b''
    for ty in range(4):
        for tx in range(4): out += sc.tile4bpp([rows[ty * 8 + y][tx * 8 + x] for y in range(8) for x in range(8)])
    out += sc.tile4bpp([4 if y < 3 or (y < 6 and (x + y) & 1) else 2 if y < 6 else 1 for y in range(8) for x in range(8)])
    pal = [(0, 0, 0), (24, 96, 184), (136, 208, 248), (72, 152, 224), (248, 248, 248)] + [(0, 0, 0)] * 11
    return out, b"".join(sc.bgr555(sc.c15(c)) for c in pal)


def make_room(n, name, grid, reads, swaps, preview=None):
    """One room's files. swaps: (cx, cy) cells that have a second look (from the high-water picture)."""
    w, h = len(grid[0]), len(grid)
    assert all(len(r) == w for r in grid) and w <= 32 and h <= 22, name
    low, high = draw_room(grid, False), draw_room(grid, True)
    sc.MAX_PALS = 7                               # palette 7 is the water's
    with tempfile.TemporaryDirectory() as tmp:
        a, b = os.path.join(tmp, 'low.png'), os.path.join(tmp, 'high.png')
        low.save(a); high.save(b)
        mp = sc.convert_map2x(a, w, h, [('alt', x, y) for x, y in swaps], alt=b)
    if preview is not None: preview.append((low, high))
    col = bytearray(32 * 22)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row): col[y * 32 + x] = sc.CELL_EXIT if ch == 'E' else sc.CELL_SOLID if ch in SOLID else sc.CELL_OPEN

    def world(es):
        return {'reads': [{'tx': x, 'ty': y, 'title': te if es else t, 'pages': pe if es else p} for x, y, t, p, te, pe in reads], 'npcs': [], '_map': n}
    sc.LANG = 'en'
    wld = sc.build_world(world(False))[0]
    sc.LANG = 'es'                                # (no dictionary is loaded: tr() leaves our Spanish as it is)
    wle = sc.build_world(world(True))[0]
    sc.LANG = 'en'
    # no doors, chests, bushes; area 0 (not one of the web's dungeons), nothing to solve, no boss, no reward; then no
    # gates, stairs, braziers, pickups, blocks or switches (see rcqUpload)
    xtr = bytes((w, h, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
    files = {'chr': mp['tiles'][:0x8000], 'ch1': mp['tiles'][0x8000:] or bytes(32), 'map': mp['meta'], 'grd': mp['grid'], 'pal': mp['pal'],
             'col': bytes(col), 'wld': wld, 'wle': wle, 'och': bytes(sc.NPC_FRAME_BYTES), 'opl': bytes(sc.MAX_NPCS * 32), 'ene': b'\0', 'xtr': xtr}
    for ext, data in files.items(): open(f'{ROOT}/data/m{n}.{ext}', 'wb').write(data)
    print(f'm{n} {name}: {mp["ntiles"]} tiles, {mp["nmeta"]} metatiles, {sum(map(len, files.values()))} bytes')
    return mp


def check_puzzle(grid):
    """Walk the Pump Hall at both levels: what each must let you reach, and what it mustn't."""
    w, h = len(grid[0]), len(grid)

    def reach(high):
        def open_(x, y):
            ch = grid[y][x]
            if high: return ch not in '#rmBVsp'
            return ch not in SOLID
        start = next((x, y - 1) for y in range(h) for x in range(w) if grid[y][x] == 'E')
        seen, todo = {start}, [start]
        while todo:
            x, y = todo.pop()
            for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= a < w and 0 <= b < h and (a, b) not in seen and open_(a, b): seen.add((a, b)); todo.append((a, b))
        return seen

    def beside(seen, c): return any((c[0] + a, c[1] + b) in seen for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    low, high = reach(False), reach(True)
    ledge = {(x, y) for y in (1, 2) for x in range(1, w - 1) if grid[y][x] == '.'}
    floor = {(x, y) for y in range(h) for x in range(w) if grid[y][x] in 'B'}
    for ok, what in ((beside(low, VALVE), 'low: the valve'), (beside(high, VALVE), 'high: the valve'), (floor <= low, 'low: all of the basin floor'),
                     (beside(low, (10, 6)), 'low: the plate'), (not ledge & low, 'low: not the north ledge'), (ledge <= high, 'high: the north ledge'),
                     (not floor & high, 'high: not the basin floor'), (not beside(high, (10, 6)), 'high: not the plate')):
        print(('  ok    ' if ok else '  WRONG ') + what)
        if not ok: raise SystemExit("the Pump Hall doesn't work")


def cut_and_add(text, name, per_map, values, base):
    """The table `name` in maps.h: its first `base` entries, then `values`."""
    m = re.search(r'(static const \w+ %s\[[^\]]*\] = \{)([^}]*)(\};)' % name, text)
    if not m: raise SystemExit(f'maps.h: no table {name}')
    old = [v.strip() for v in m.group(2).split(',')]
    if len(old) < base: raise SystemExit(f'maps.h: {name} has {len(old)} entries, under {base}')
    return text[:m.start()] + m.group(1) + ', '.join(old[:base] + [str(v) for v in values]) + m.group(3) + text[m.end():]


def main():
    preview = []
    check_puzzle(PUMP_HALL)
    swaps = [(RAFT, y) for y in range(BY, BY + BH)] + DOCKS + [VALVE]
    mp = make_room(BASE, 'Pump Hall', PUMP_HALL, READS, swaps, preview)
    rooms = [(BASE, 'Pump Hall', mp, 3, 1)]       # (number, name, its data, song, dark: 1 never)
    chr_, pal = water()
    open(f'{ROOT}/data/water.chr', 'wb').write(chr_)
    open(f'{ROOT}/data/water.pal', 'wb').write(pal)

    asm = ['; Generated by tools/extrarooms.py. Do not edit.', '.include "hdr.asm"', '']
    for n, *_ in rooms:
        for sec, parts in (('c', ['chr']), ('d', ['ch1']), ('', ['map', 'grid', 'pal', 'col', 'wld', 'och', 'opl', 'ene', 'xtr']), ('e', ['wle'])):
            asm.append(f'.section ".map{n}{sec}" superfree')
            for q in parts: asm += [f'm{n}_{q}:', f'.incbin "data/m{n}.{"grd" if q == "grid" else q}"']
            asm += ['.ends', '']
    asm += ['.section ".water" superfree', 'water_chr:', '.incbin "data/water.chr"', 'water_pal:', '.incbin "data/water.pal"', '.ends', '']
    open(f'{ROOT}/src/extrarooms.asm', 'w').write('\n'.join(asm))

    sw = mp['swap_meta']
    base_meta = struct.unpack(f'<{len(mp["grid"]) // 2}H', mp['grid'])
    w = len(PUMP_HALL[0])
    J = lambda v: ', '.join(map(str, v))
    open(f'{ROOT}/src/extrarooms.h', 'w').write(f'''/* Generated by tools/extrarooms.py. Do not edit. */
#define MAP_PUMP {BASE}
#define BASIN_X {BX}   /* the Pump Hall's basin, in cells */
#define BASIN_Y {BY}
#define BASIN_W {BW}
#define BASIN_H {BH}
#define RAFT_X {RAFT}
#define VALVE_X {VALVE[0]}
#define VALVE_Y {VALVE[1]}
#define PUMP_INX {8 * 16}   /* where you come in */
#define PUMP_INY {12 * 16 + 4}
#define WATER_TILES 17
/* metatiles with the water low and high: the raft's cells, north to south, the docks, then the valve */
static const u16 pumpLow[{len(sw)}] = {{{J(base_meta[y * w + x] for x, y in swaps)}}};
static const u16 pumpHigh[{len(sw)}] = {{{J(sw)}}};
static const u8 pumpDockY[2] = {{{J(y for _, y in DOCKS)}}};  /* (both in the raft's column) */
static const u8 basinPlate[2] = {{10, 6}};   /* stays solid when the basin's dry */
''')

    p = f'{ROOT}/maps.h'
    t = open(p, encoding='latin-1').read()
    k = len(rooms)
    t, c = re.subn(r'#define MAP_COUNT \d+', f'#define MAP_COUNT {BASE + k}', t)
    if c != 1: raise SystemExit('maps.h: MAP_COUNT?')
    for name, per, vals in (('mapRiver', 1, [0] * k), ('owIdx', 1, [255] * k), ('mapSong', 1, [r[3] for r in rooms]), ('mapDark', 1, [r[4] for r in rooms]),
                            ('carLane', 2, [0] * 2 * k), ('birdTx', 2, [255] * 2 * k), ('birdTy', 2, [255] * 2 * k),
                            ('nbN', 1, [255] * k), ('nbS', 1, [255] * k), ('nbE', 1, [255] * k), ('nbW', 1, [255] * k)):
        t = cut_and_add(t, name, per, vals, BASE * per)
    # each map's lights run from lightOff[map] to lightOff[map + 1]: one entry more than the maps (and no lights here)
    last = re.search(r'static const u16 lightOff\[\d+\] = \{([^}]*)\};', t).group(1).split(',')[BASE].strip()
    t = cut_and_add(t, 'lightOff', 1, [last] * k, BASE + 1)
    t = re.sub(r'lightOff\[\d+\]', f'lightOff[{BASE + 1 + k}]', t)
    t = '\n'.join(l for l in t.split('\n') if not ((m := re.match(r'extern char m(\d+)_', l)) and int(m.group(1)) >= BASE))
    ext = ['extern char ' + ', '.join(f'm{n}_{q}' for q in 'chr ch1 map grid pal col wld och opl ene xtr wle'.split()) + f';  /* {name}: {m_["ntiles"]} tiles, {m_["nmeta"]} metatiles */'
           for n, name, m_, *_ in rooms]
    a = [i for i, l in enumerate(t.split('\n')) if re.match(r'extern char m%d_' % (BASE - 1), l)][-1]
    ls = t.split('\n'); ls[a + 1:a + 1] = ext
    open(p, 'w', encoding='latin-1').write('\n'.join(ls))

    p = f'{ROOT}/src/maploader.c'
    ls = [l for l in open(p).read().split('\n') if not ((m := re.match(r'    case (\d+): rcqUpload\(', l)) and int(m.group(1)) >= BASE)]
    a = [i for i, l in enumerate(ls) if l.startswith(f'    case {BASE - 1}: rcqUpload(')]
    if len(a) != 1: raise SystemExit('maploader.c: no last map?')
    ls[a[0] + 1:a[0] + 1] = [f'    case {n}: rcqUpload(&m{n}_chr, &m{n}_ch1, &m{n}_map, &m{n}_grid, &m{n}_pal, &m{n}_col, lang ? &m{n}_wle : &m{n}_wld, &m{n}_och, '
                             f'&m{n}_opl, &m{n}_ene, &m{n}_xtr); rcqAnim(0, 0, 0); break;' for n, *_ in rooms]
    open(p, 'w').write('\n'.join(ls))

    if len(sys.argv) > 1:
        low, high = preview[0]
        wet = high.copy()
        for y in range(BY * C, (BY + BH) * C):
            for x in range(BX * C, (BX + BW) * C):
                if x // C == RAFT: continue
                q = (136, 208, 248) if (y % 8 == 3 and (x + (6 if (y // 8) & 1 else 0)) % 16 < 7) else (24, 96, 184)
                wet.putpixel((x, y), tuple((i + j) // 2 for i, j in zip(wet.getpixel((x, y)), q)))
        out = Image.new('RGB', (low.width * 2 + 10, low.height), 'white')
        out.paste(low, (0, 0)); out.paste(wet, (low.width + 10, 0)); out.save(sys.argv[1])


if __name__ == '__main__':
    main()
