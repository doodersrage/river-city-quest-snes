#!/usr/bin/env python3
"""Convert the exported River City Quest maps and sprites into SNES data.

Backgrounds: 4bpp tiles (deduplicated, with H/V flips), up to 8 palettes of 15 colours,
and a 64x64 tilemap in the SNES four-screen layout. Collision: one byte per 16px cell.
Sprites: 4bpp 16x16 frames laid out 8 per row as the PPU expects, plus one palette.

Usage: snesconv.py <export-heroDir> <repo-root>
Writes <repo-root>/data/*, maps.asm, maps.h and src/maploader.c for the ROM build.
"""
import json
import struct, os, sys
from PIL import Image

MAX_PALS, PAL_COLORS, MAX_TILES = 8, 15, 1024

# BG3 (the 2bpp text layer) shares CGRAM 1-3 with BG palette 0, so those three
# colours are fixed in every map: box fill, gold (titles and frame), white (text).
def hexc(h):
    return (int(h[1:3], 16) >> 3, int(h[3:5], 16) >> 3, int(h[5:7], 16) >> 3)
# The text layer (BG3, 2bpp) owns BG palette 0's first seven colours (stage 12): text palette 0 is fill, shadow,
# white (CGRAM 1-3); text palette 1 is fill, shadow, gold (CGRAM 5-7). CGRAM 4 is free for the map (a spare grey).
# While a window is open, an HDMA gradient rewrites the two fills line by line.
TEXT_FILL, TEXT_SHADOW = hexc('#1e2848'), hexc('#0a0c1a')
TEXT_COLORS = [TEXT_FILL, TEXT_SHADOW, hexc('#f4f1e8'), hexc('#3a3644'), TEXT_FILL, TEXT_SHADOW, hexc('#f2c14e')]
TEXT_DUP = len(TEXT_COLORS) - len(set(TEXT_COLORS))   # entries palette 0 spends twice


def c15(rgb):
    r, g, b = rgb[:3]
    return (r >> 3, g >> 3, b >> 3)


def bgr555(c):
    r, g, b = c
    v = r | (g << 5) | (b << 10)
    return bytes((v & 0xFF, v >> 8))


def dist(a, b):
    return (a[0] - b[0]) ** 2 * 3 + (a[1] - b[1]) ** 2 * 4 + (a[2] - b[2]) ** 2 * 2


def nearest(c, pal):
    return min(range(len(pal)), key=lambda i: dist(c, pal[i]))


def untile4bpp(b):
    """32 bytes SNES 4bpp -> 64 palette indices, row-major."""
    return [sum(((b[y * 2 + (p & 1) + (16 if p >= 2 else 0)] >> (7 - x)) & 1) << p for p in range(4)) for y in range(8) for x in range(8)]


def scale2x_idx(rows):
    """Scale2x on a 2-D list of palette indices."""
    H, W = len(rows), len(rows[0])
    at = lambda x, y: rows[min(H - 1, max(0, y))][min(W - 1, max(0, x))]
    out = [[0] * (W * 2) for _ in range(H * 2)]
    for y in range(H):
        for x in range(W):
            B, D, E, F, Hh = at(x, y - 1), at(x - 1, y), at(x, y), at(x + 1, y), at(x, y + 1)
            out[2 * y][2 * x] = D if D == B and B != F and D != Hh else E
            out[2 * y][2 * x + 1] = F if B == F and B != D and F != Hh else E
            out[2 * y + 1][2 * x] = D if D == Hh and D != B and Hh != F else E
            out[2 * y + 1][2 * x + 1] = F if Hh == F and D != Hh and B != F else E
    return out


def tile4bpp(idx):
    """idx: 64 palette indices (0-15), row-major -> 32 bytes SNES 4bpp planar."""
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            v = idx[y * 8 + x]
            bit = 7 - x
            for p in range(4):
                if v >> p & 1:
                    off = y * 2 + (p & 1) + (16 if p >= 2 else 0)
                    out[off] |= 1 << bit
    return bytes(out)


def reduce_colors(im, n):
    """Median-cut the image to n colours (in 15-bit space)."""
    q = im.quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return q.convert('RGB')


def tiles_of(im):
    W, H = im.size
    px = im.load()
    out = []
    for ty in range(0, H, 8):
        for tx in range(0, W, 8):
            out.append([c15(px[tx + x, ty + y]) for y in range(8) for x in range(8)])
    return out, W // 8, H // 8


def pack_palettes(tiles, allow_remap):
    """Greedy-pack each tile's colour set into <=8 palettes of <=15 colours."""
    sets = [frozenset(t) for t in tiles]
    order = sorted(set(sets), key=len, reverse=True)
    pals = [set(TEXT_COLORS)]
    assign = {}
    for s in order:
        if len(s) > PAL_COLORS and not allow_remap:
            return None
        best, cost = None, None
        for i, p in enumerate(pals):
            u = len(p | s)
            if u <= PAL_COLORS - (TEXT_DUP if i == 0 else 0) and (cost is None or u - len(p) < cost):
                best, cost = i, u - len(p)
        if best is None and len(pals) < MAX_PALS and len(s) <= PAL_COLORS:
            pals.append(set(s)); best = len(pals) - 1
        elif best is None:
            if not allow_remap:
                return None
            # Fit by remapping: pick the palette that represents this tile best.
            def err(p):
                pl = list(p) or [(0, 0, 0)]
                return sum(min(dist(c, q) for q in pl) for c in s)
            if len(pals) < MAX_PALS:
                pals.append(set(sorted(s, key=lambda c: -sum(1 for t in tiles for x in t if x == c))[:PAL_COLORS]))
                best = len(pals) - 1
            else:
                best = min(range(len(pals)), key=lambda i: err(pals[i]))
        else:
            pals[best] |= s
        assign[s] = best
    out = [TEXT_COLORS + sorted(pals[0] - set(TEXT_COLORS))] + [sorted(p) for p in pals[1:]]
    return out, [assign[s] for s in sets]


def cluster_palettes(tiles, iters=10):
    """Stage 12: tiles into MAX_PALS palettes of PAL_COLORS colours by clustering, as SNES graphics tools do.
    Each palette's colours are fitted (weighted k-means, snapped to colours the art really uses) to the tiles that use
    it, every tile moves to the palette that reproduces it best, and round again. Shaded art has too many colour
    combinations to pack exactly; this spreads the loss thin instead of forcing whole tiles into a wrong palette.
    Palette 0 keeps the text layer's three colours. Returns (palettes, assignment) like pack_palettes."""
    import numpy as np
    W = np.array([3.0, 4.0, 2.0])
    # unique tiles by their colour histogram: (colours, counts)
    sig = {}
    for t in tiles:
        cs = {}
        for c in t: cs[c] = cs.get(c, 0) + 1
        k = tuple(sorted(cs.items()))
        sig.setdefault(k, 0); sig[k] += 1
    uniq = list(sig.items())
    U = [(np.array([c for c, _ in k], float), np.array([n for _, n in k], float) * mult) for k, mult in uniq]
    allc = sorted({c for t in tiles for c in t})
    A = np.array(allc, float)
    text = np.array(TEXT_COLORS, float)

    def tile_err(cols, cnt, pal):
        d = (((cols[:, None, :] - pal[None, :, :]) ** 2) * W).sum(2).min(1)
        return float((d * cnt).sum())

    # start: group tiles by their average colour (k-means on the averages, k = MAX_PALS)
    avg = np.array([(c * n[:, None]).sum(0) / n.sum() for c, n in U])
    wt = np.array([n.sum() for _, n in U])
    cent = avg[np.argsort(-wt)[:MAX_PALS]].copy()
    for _ in range(8):
        lab = (((avg[:, None, :] - cent[None, :, :]) ** 2) * W).sum(2).argmin(1)
        for j in range(len(cent)):
            m = lab == j
            if m.any(): cent[j] = (avg[m] * wt[m, None]).sum(0) / wt[m].sum()
    assign = list(lab)
    pals = None
    for it in range(iters):
        pals = []
        for j in range(MAX_PALS):
            fixed = text if j == 0 else np.zeros((0, 3))
            room = PAL_COLORS - len(fixed)
            hist = {}
            for (c, n), a in zip(U, assign):
                if a != j: continue
                for ci, ni in zip(map(tuple, c), n): hist[ci] = hist.get(ci, 0) + ni
            if not hist:
                pals.append(np.vstack([fixed, A[:1]]) if len(fixed) else A[:1]); continue
            C = np.array(list(hist.keys()), float); N = np.array(list(hist.values()), float)
            if len(C) <= room:
                P = C
            else:
                P = C[np.argsort(-N)[:room]].copy()     # weighted k-means from the most used colours
                for _ in range(6):
                    l2 = (((C[:, None, :] - P[None, :, :]) ** 2) * W).sum(2).argmin(1)
                    for q in range(room):
                        m = l2 == q
                        if m.any(): P[q] = (C[m] * N[m, None]).sum(0) / N[m].sum()
                # snap each centre to the nearest colour the art uses (keeps ramps exact, no muddy in-betweens)
                P = np.array([C[(((C - p) ** 2) * W).sum(1).argmin()] for p in P])
                P = np.unique(P, axis=0)
            pals.append(np.vstack([fixed, P]) if len(fixed) else P)
        new = [min(range(MAX_PALS), key=lambda j: tile_err(c, n, pals[j])) for c, n in U]
        if new == assign and it: break
        assign = new
    # back to the per-tile lists this module uses
    key_of = {k: i for i, (k, _) in enumerate(uniq)}
    out_pals = []
    for j, P in enumerate(pals):
        cols = [tuple(int(v) for v in row) for row in P]
        if j == 0: cols = TEXT_COLORS + sorted(set(cols) - set(TEXT_COLORS))
        else: cols = sorted(set(cols))
        out_pals.append(cols)
    res = []
    for t in tiles:
        cs = {}
        for c in t: cs[c] = cs.get(c, 0) + 1
        res.append(assign[key_of[tuple(sorted(cs.items()))]])
    return out_pals, res


ANIM_MAX = 160     # animated tiles a map may have (four frames each; the ROM copies 32 a VBlank)
LAST_ANIM = None   # (first tile, count, four frames of tile data) for the last convert_bg call


def convert_bg(path, extra=(), flip_dedup=True, frames=()):
    """Tiles, 64x64 tilemap and palettes for one map. Tile 0 is left blank (colour 0, so the
    backdrop shows) for the area outside rooms smaller than the screen. `extra` is a list of
    8x8 tiles (64 15-bit colours each) to add with the same palettes, e.g. opened chests;
    their tilemap entries are returned in the same order."""
    global LAST_ANIM
    LAST_ANIM = None
    src = Image.open(path).convert('RGB')
    # Stage 12: the animation frames (water, flames) go through the same colour reduction, stacked under the map
    fims = [Image.open(f).convert('RGB') for f in frames if os.path.exists(f)]
    if len(fims) != 3 or any(f.size != src.size for f in fims): fims = []
    W0, H0 = src.size
    if fims:
        stack = Image.new('RGB', (W0, H0 * 4))
        for k, f in enumerate([src] + fims): stack.paste(f, (0, H0 * k))
        src = stack
    def split(im):
        if not fims: return tiles_of(im)
        parts = [tiles_of(im.crop((0, H0 * k, W0, H0 * (k + 1)))) for k in range(4)]
        return [p[0] for p in parts], parts[0][1], parts[0][2]
    def joined(fr):   # for choosing palettes: an animated tile needs the colours of all its frames
        if not fims: return fr
        return [f0 if f0 == f1 == f2 == f3 else f0 + f1 + f2 + f3 for f0, f1, f2, f3 in zip(*fr)]
    result = None
    im = src if len({c15(c) for _, c in src.getcolors(1 << 24)}) <= 120 else None
    if im:
        fr, tw, th = split(im)
        r = pack_palettes(joined(fr), allow_remap=False)
        if r: result = (fr, tw, th, r)
    if not result:
        # too many colour combinations to pack exactly (the stage 12 shaded art, on most maps): cluster instead,
        # from the art's own colours (64 at most, so the k-means stays quick)
        im = src if len({c15(c) for _, c in src.getcolors(1 << 24)}) <= 64 else reduce_colors(src, 64)
        fr, tw, th = split(im)
        result = (fr, tw, th, cluster_palettes(joined(fr)))
    fr, tw, th, (pals, assign) = result
    tiles = fr[0] if fims else fr
    animated = [i for i in range(len(tiles)) if fims and not (fr[0][i] == fr[1][i] == fr[2][i] == fr[3][i])]
    if len(animated) > 4 * ANIM_MAX: animated = []   # (a map that changes everywhere: keep it still)

    chr_data, lookup = [bytes(32)], {}

    def add(idx):
        key = tuple(idx)
        if key not in lookup:
            n = len(chr_data)
            chr_data.append(tile4bpp(idx))
            lookup[key] = (n, 0, 0)
            if flip_dedup:
                rows = [idx[y * 8:(y + 1) * 8] for y in range(8)]
                h = tuple(v for r in rows for v in r[::-1])
                v = tuple(v for r in rows[::-1] for v in r)
                hv = tuple(v for r in rows[::-1] for v in r[::-1])
                lookup.setdefault(h, (n, 1, 0)); lookup.setdefault(v, (n, 0, 1)); lookup.setdefault(hv, (n, 1, 1))
        return lookup[key]

    def entry(idx, pi):
        n, hf, vf = add(idx)
        return n | (pi << 10) | (hf << 14) | (vf << 15)

    def ix(t, pal):
        return [pal.index(c) + 1 if c in pal else nearest(c, pal) + 1 for c in t]
    anim_set = set(animated)
    entries = []
    for i, (t, pi) in enumerate(zip(tiles, assign)):
        entries.append(None if i in anim_set else entry(ix(t, pals[pi]), pi))
    extra_entries = []
    for t in extra:
        pi = min(range(len(pals)), key=lambda i: sum(min(dist(c, q) for q in pals[i]) for c in t))
        extra_entries.append(entry([nearest(c, pals[pi]) + 1 for c in t], pi))
    # animated tiles last, one slot per different four-frame tile, so the ROM can rewrite them as one block
    if animated:
        first, slots, frames_data = len(chr_data), {}, [[], [], [], []]
        for i in animated:
            pal = pals[assign[i]]
            key = (assign[i],) + tuple(tuple(ix(fr[k][i], pal)) for k in range(4))
            if key not in slots:
                if len(slots) >= ANIM_MAX:   # out of slots: this one stays still (frame 0)
                    entries[i] = entry(list(key[1]), assign[i]); continue
                slots[key] = len(chr_data)
                chr_data.append(tile4bpp(list(key[1])))
                for k in range(4): frames_data[k].append(tile4bpp(list(key[1 + k])))
            entries[i] = slots[key] | (assign[i] << 10)
        if slots:
            LAST_ANIM = (first, len(slots), b''.join(b''.join(f) for f in frames_data))
    if len(chr_data) > MAX_TILES:
        raise SystemExit(f'{path}: {len(chr_data)} tiles, over the {MAX_TILES} limit')

    # 64x64 tilemap in four 32x32 screens: TL, TR, BL, BR. Unused cells stay tile 0 (blank).
    tm = bytearray(64 * 64 * 2)
    for cy in range(th):
        for cx in range(tw):
            e = entries[cy * tw + cx]
            off = tm_offset(cx, cy)
            tm[off * 2] = e & 0xFF; tm[off * 2 + 1] = e >> 8
    palbin = bytearray()
    for i in range(MAX_PALS):
        p = pals[i] if i < len(pals) else []
        palbin += bgr555((0, 0, 0))
        for j in range(PAL_COLORS):
            palbin += bgr555(p[j] if j < len(p) else (0, 0, 0))
    return b''.join(chr_data), bytes(tm), bytes(palbin), len(chr_data), len(pals), extra_entries


# ---------- Stage 13: maps at double size, as metatiles ----------
TILE_IDS = 2048    # a map entry keeps 11 bits of tile number (plus 3 of palette and 2 of flips)


def scale2x(im):
    """EPX/Scale2x: double a pixel-art image, rounding diagonals instead of making blocks."""
    import numpy as np
    a = np.array(im.convert('RGB'))
    H, W, _ = a.shape
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode='edge')
    B, D, E, F, Hh = p[0:H, 1:W + 1], p[1:H + 1, 0:W], p[1:H + 1, 1:W + 1], p[1:H + 1, 2:W + 2], p[2:H + 2, 1:W + 1]
    eq = lambda x, y: (x == y).all(-1)
    c = lambda m: m[..., None]
    out = np.zeros((H * 2, W * 2, 3), a.dtype)
    out[0::2, 0::2] = np.where(c(eq(D, B) & ~eq(B, F) & ~eq(D, Hh)), D, E)
    out[0::2, 1::2] = np.where(c(eq(B, F) & ~eq(B, D) & ~eq(F, Hh)), F, E)
    out[1::2, 0::2] = np.where(c(eq(D, Hh) & ~eq(D, B) & ~eq(Hh, F)), D, E)
    out[1::2, 1::2] = np.where(c(eq(Hh, F) & ~eq(D, Hh) & ~eq(B, F)), F, E)
    return Image.fromarray(out)


def convert_map2x(path, w, h, swaps=(), alt=None, opened=None, frames=()):
    """A map for the streaming engine (stage 13). Cells are 32 px: 4x4 tiles, one metatile each.
    Returns dict: tiles (bytes, 32 a tile), meta (16 words a metatile), grid (a metatile number a cell), pal,
    swap_meta (the metatile for each (key, cx, cy) in swaps), anim (first id, count, frames bytes) or None."""
    def big(p):
        im = Image.open(p).convert('RGB')
        return im if im.width >= w * 32 else scale2x(im)   # (stage 13b art comes from the exporter at full size)
    base = big(path)
    fims = [big(f) for f in frames if os.path.exists(f)]
    if len(fims) != 3: fims = []
    imgs = {'alt': big(alt) if alt else None, 'open': big(opened) if opened else None}
    # every 8x8 tile we need: the map's (with its frames) and the swap cells'
    def tiles_at(im, x0, y0):
        px = im.load()
        return [c15(px[x0 + x, y0 + y]) for y in range(8) for x in range(8)]
    cells = []   # per cell: 16 lists of frames
    for cy in range(h):
        for cx in range(w):
            ts = []
            for ty in range(4):
                for tx in range(4):
                    x0, y0 = cx * 32 + tx * 8, cy * 32 + ty * 8
                    fr = [tiles_at(base, x0, y0)] + [tiles_at(f, x0, y0) for f in fims]
                    ts.append(fr)
            cells.append(ts)
    # animated tiles are pinned in VRAM and copied in VBlank: too many and the map stays still
    moving = {tuple(map(tuple, fr)) for c in cells for fr in c if any(f != fr[0] for f in fr[1:])}
    if len(moving) > 96:
        print(f'{path}: {len(moving)} animated tiles, over 96: no animation')
        cells = [[[fr[0]] for fr in c] for c in cells]
    swap_cells = []
    for key, cx, cy in swaps:
        im = imgs[key]
        swap_cells.append([[tiles_at(im, cx * 32 + tx * 8, cy * 32 + ty * 8)] for ty in range(4) for tx in range(4)])
    all_tiles = [fr for c in cells + swap_cells for fr in c]
    joined = [fr[0] if all(f == fr[0] for f in fr) else sum(fr, []) for fr in all_tiles]
    # palettes: exact if they pack, else clustered
    r = pack_palettes(joined, allow_remap=False) if len(set(c for t in joined for c in t)) <= 120 else None
    if not r:
        cols = sorted(set(c for t in joined for c in t))
        if len(cols) > 64:   # bring the colour count down first so the clustering stays quick
            im = Image.new('RGB', (len(joined) * 8, 8 * max(1, max(len(t) for t in joined) // 64)))
            red = reduce_colors(base, 64)
            keep = {c15(c) for _, c in red.getcolors(1 << 24)}
            remap = {c: min(keep, key=lambda k: dist(c, k)) for c in cols}
            all_tiles = [[[remap[c] for c in f] for f in fr] for fr in all_tiles]
            joined = [fr[0] if all(f == fr[0] for f in fr) else sum(fr, []) for fr in all_tiles]
        r = cluster_palettes(joined)
    pals, assign = r
    def ix(t, pal):
        return [pal.index(c) + 1 if c in pal else nearest(c, pal) + 1 for c in t]
    tiles, lookup, anim_keys, anim_frames = [bytes(32)], {(0,) * 64: (0, 0, 0)}, {}, [[], [], [], []]   # tile 0 blank
    def static_id(idx):
        key = tuple(idx)
        if key in lookup: return lookup[key]
        n = len(tiles); tiles.append(tile4bpp(idx)); lookup[key] = (n, 0, 0)
        rows = [idx[y * 8:(y + 1) * 8] for y in range(8)]
        lookup.setdefault(tuple(v for rr in rows for v in rr[::-1]), (n, 1, 0))
        lookup.setdefault(tuple(v for rr in rows[::-1] for v in rr), (n, 0, 1))
        lookup.setdefault(tuple(v for rr in rows[::-1] for v in rr[::-1]), (n, 1, 1))
        return lookup[key]
    entries = []
    for fr, pi in zip(all_tiles, assign):
        pal = pals[pi]
        if all(f == fr[0] for f in fr):
            n, hf, vf = static_id(ix(fr[0], pal))
            entries.append(['s', n, pi, hf, vf])
        else:
            key = (pi,) + tuple(tuple(ix(f, pal)) for f in fr)
            anim_keys.setdefault(key, len(anim_keys))
            entries.append(['a', anim_keys[key], pi, 0, 0])
    nstatic = len(tiles)
    for key, k in sorted(anim_keys.items(), key=lambda kv: kv[1]):
        tiles.append(tile4bpp(list(key[1])))
        for f in range(4): anim_frames[f].append(tile4bpp(list(key[1 + f])))
    if len(tiles) > TILE_IDS: raise SystemExit(f'{path}: {len(tiles)} tiles, over the {TILE_IDS} a map can name')
    def word(e):
        n = e[1] + (nstatic if e[0] == 'a' else 0)
        return n | (e[2] << 11) | (e[3] << 14) | (e[4] << 15)
    metas, meta_of = [], {}
    def meta(ents):
        key = tuple(word(e) for e in ents)
        if key not in meta_of: meta_of[key] = len(metas); metas.append(key)
        return meta_of[key]
    grid = [meta(entries[i * 16:(i + 1) * 16]) for i in range(len(cells))]
    off = len(cells) * 16
    swap_meta = [meta(entries[off + k * 16: off + (k + 1) * 16]) for k in range(len(swap_cells))]
    palbin = bytearray()
    for i in range(MAX_PALS):
        pl = pals[i] if i < len(pals) else []
        palbin += bgr555((0, 0, 0))
        for j in range(PAL_COLORS):
            palbin += bgr555(pl[j] if j < len(pl) else (0, 0, 0))
    return {'tiles': b''.join(tiles), 'ntiles': len(tiles), 'meta': b''.join(struct.pack('<16H', *m) for m in metas),
            'nmeta': len(metas), 'grid': struct.pack(f'<{len(grid)}H', *grid), 'pal': bytes(palbin), 'swap_meta': swap_meta,
            'anim': (nstatic, len(anim_keys), b''.join(b''.join(f) for f in anim_frames)) if anim_keys else None}


def tm_offset(cx, cy):
    return ((cy // 32) * 2 + (cx // 32)) * 1024 + (cy % 32) * 32 + (cx % 32)


def convert_sprite_strip(path):
    """16px-tall strip of 16x16 frames -> OBJ tiles (frame f at tile 2f, row width 16 tiles)."""
    im = Image.open(path).convert('RGBA')
    px = im.load()
    colors = sorted({c15(px[x, y]) for x in range(im.width) for y in range(im.height) if px[x, y][3] > 0})
    if len(colors) > 15:
        raise SystemExit(f'{path}: {len(colors)} colours, over 15')
    frames = im.width // 16
    if frames > 8:
        raise SystemExit('more than 8 frames per strip not supported yet')
    sheet = [bytes(32)] * 32   # two rows of 16 tiles
    for f in range(frames):
        for (qx, qy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
            idx = []
            for y in range(8):
                for x in range(8):
                    p = px[f * 16 + qx * 8 + x, qy * 8 + y]
                    idx.append(colors.index(c15(p)) + 1 if p[3] > 0 else 0)
            sheet[qy * 16 + f * 2 + qx] = tile4bpp(idx)
    pal = bgr555((0, 0, 0)) + b''.join(bgr555(c) for c in colors) + bgr555((0, 0, 0)) * (15 - len(colors))
    return b''.join(sheet), pal


def convert_hero32(path):
    """Stage 12: the 16x32 hero, streamed a frame at a time. Each frame is two 128-byte chunks, laid out for OBJ
    tiles 0-3 (the top and bottom sprites' upper rows) and 16-19 (their lower rows): the ROM copies the chunks to
    those two places when the frame changes. Returns (chr, pal, frames)."""
    im = Image.open(path).convert('RGBA')
    px = im.load()
    colors = sorted({c15(px[x, y]) for x in range(im.width) for y in range(im.height) if px[x, y][3] > 0})
    if len(colors) > 15:
        raise SystemExit(f'{path}: {len(colors)} colours, over 15')
    def t(f, x0, y0):
        return tile4bpp([colors.index(c15(px[f * 16 + x0 + x, y0 + y])) + 1 if px[f * 16 + x0 + x, y0 + y][3] > 0 else 0
                         for y in range(8) for x in range(8)])
    out = b''
    frames = im.width // 16
    for f in range(frames):
        out += t(f, 0, 0) + t(f, 8, 0) + t(f, 0, 16) + t(f, 8, 16)     # chunk A: tiles 0-3
        out += t(f, 0, 8) + t(f, 8, 8) + t(f, 0, 24) + t(f, 8, 24)     # chunk B: tiles 16-19
    pal = bgr555((0, 0, 0)) + b''.join(bgr555(c) for c in colors) + bgr555((0, 0, 0)) * (15 - len(colors))
    return out, pal, frames


# ---------- Stage 2: text, signs, NPCs, font ----------
BOX_COLS, BOX_LINES = 28, 4
WLD_GRID, WLD_NNPC, WLD_NTXT, WLD_NPCS, MAX_NPCS = 0, 704, 705, 706, 4
WLD_TOFS = WLD_NPCS + MAX_NPCS * 15   # NPC_REC
ASCII_FIX = {'‘': "'", '’': "'", '“': '"', '”': '"', '—': '-', '–': '-', '…': '...', 'é': 'e'}


# stage 15e: Spanish. LANG is 'es' while the converter writes the Spanish twin of a text; accented letters are
# the font's extra glyphs (codes 137 on, tiles 106 on: convert_font); capitals lose their accents (8x8 letters
# fill the cell).
LANG = 'en'
ES_DICT, ESX_DICT, ESP_PATS, ES_FRAG = {}, {}, [], []
ES_CODES = {'á': 137, 'é': 138, 'í': 139, 'ó': 140, 'ú': 141, 'ñ': 142, 'ü': 143, '¿': 144, '¡': 145}
ES_PLAIN = {'Á': 'A', 'É': 'E', 'Í': 'I', 'Ó': 'O', 'Ú': 'U', 'Ñ': 'N', 'Ü': 'U', 'à': 'a', 'è': 'e', 'ò': 'o', 'º': 'o', 'ª': 'a', '«': '"', '»': '"'}


LANG_H = []


def c_lit(t):
    out = ''
    for ch in t.encode('latin-1'):
        out += {10: '\\n', 12: '\\f', 34: '\\"', 92: '\\\\'}.get(ch) or (chr(ch) if 32 <= ch < 127 else '\\%03o' % ch)
    return '"' + out + '"'


def ui_tables(root):
    """src/lang_es.h: every C literal of the ROM's own with a Spanish twin, sorted for L()'s binary search"""
    import re, glob
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from ui_es import UI_ES, UI_KEEP
    global LANG
    lits = set()
    for f in glob.glob(os.path.join(root, 'src', '*.c')) + [os.path.join(root, 'maps.h')]:
        if os.path.basename(f) in ('maploader.c',): continue
        for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"', open(f).read()):
            t = m.group(1).replace('\\n', '\n').replace('\\f', '\f').replace('\\"', '"')
            if re.search('[A-Za-z]{2}', t) and not t.endswith('.h') and t not in UI_KEEP: lits.add(t)
    pairs = {}
    for t in lits:
        es = UI_ES.get(t)
        if es is None:
            for k in (t, t.title(), t.capitalize()):
                if k in ESX_DICT or k in ES_DICT: es = ES_DICT.get(k) or ESX_DICT[k]; break
            if es is not None and t.isupper(): es = es.upper()
        if es is None or es == t: continue
        LANG = 'es'; e = ascii_text(es); LANG = 'en'
        pairs[ascii_text(t).encode('latin-1')] = e.encode('latin-1')
    keys = sorted(pairs)
    LANG_H.extend([f'#define UI_N {len(keys)}',
                   'static const char *const uiEn[%d] = {%s};' % (len(keys), ', '.join(c_lit(k.decode('latin-1')) for k in keys)),
                   'static const char *const uiEs[%d] = {%s};' % (len(keys), ', '.join(c_lit(pairs[k].decode('latin-1')) for k in keys))])
    return len(keys)


def load_es(exp):
    import re
    d = json.load(open(os.path.join(exp, 'es.json')))
    ES_DICT.update(d['ES']); ESX_DICT.update(d['ESX'])
    for src, to in d['ESP']:
        ESP_PATS.append((re.compile(src), re.sub(r'\$(\d)', r'\\\1', to)))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from ui_es import SYS_ES
    ESX_DICT.update(SYS_ES)
    ES_FRAG.extend(sorted((k for k in ESX_DICT if len(k) >= 10), key=len, reverse=True))


def tr(t):
    """web tr(): the exact string, else a pattern, else as it was"""
    if LANG != 'es' or not isinstance(t, str): return t
    if t in ES_DICT: return ES_DICT[t]
    if t in ESX_DICT: return ESX_DICT[t]
    for rx, to in ESP_PATS:
        if rx.search(t): return rx.sub(to, t)
    return t


def tr_long(t):
    """web trLong(): tr(), else the longer known sentences inside it"""
    if LANG != 'es': return t
    u = tr(t)
    if u != t: return u
    for k in ES_FRAG:
        if k in t: t = t.replace(k, ESX_DICT[k])
    return t


def ascii_text(t):
    if LANG == 'es':
        t = ''.join(ES_PLAIN.get(c, c) for c in t)
        t = ''.join(chr(ES_CODES[c]) if c in ES_CODES else ASCII_FIX.get(c, c) for c in t)
        return ''.join(c if 32 <= ord(c) < 127 or 137 <= ord(c) <= 145 or c in '\n\f' else '?' for c in t)
    t = ''.join(ASCII_FIX.get(c, c) for c in t)
    return ''.join(c if 32 <= ord(c) < 127 or c in '\n\f' else '?' for c in t)   # (line breaks stay: src/lang_es.h's strings have them)


def wrap(text):
    """Word-wrap to BOX_COLS and split into pages of BOX_LINES lines."""
    lines, cur = [], ''
    for w in ascii_text(text).split():
        while len(w) > BOX_COLS:
            if cur: lines.append(cur); cur = ''
            lines.append(w[:BOX_COLS]); w = w[BOX_COLS:]
        if not cur: cur = w
        elif len(cur) + 1 + len(w) <= BOX_COLS: cur += ' ' + w
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return [lines[i:i + BOX_LINES] for i in range(0, len(lines), BOX_LINES)] or [['']]


def encode_text(title, pages):
    """title NUL, then pages: lines joined by 0x0A, pages by 0x0C, end NUL. (In Spanish, translated first.)"""
    if LANG == 'es':
        title, pages = tr(title), [tr_long(p) for p in pages]
    out = bytearray(ascii_text(title)[:BOX_COLS].encode('latin-1') + b'\0')
    allp = [pg for p in pages for pg in wrap(p)]
    out += b'\x0c'.join(b'\n'.join(l.encode('latin-1') for l in pg) for pg in allp) + b'\0'
    return bytes(out)


GIFT_ITEMS = ['hook', 'powder', 'lantern', 'shield', 'bug', 'can', 'balls', 'shoes', 'bike', 'bottle']   # ITEM_* in the ROM, from 1
NPC_REC = 15
ARCADE = set()   # (map, text) of the pinball machines
MINIS = ['bat', 'hoops', 'tennis', 'derby', 'trail', 'race', 'pin']   # minigame kind 1, 2, ... (NPC byte 13)
MINI_BUILT = ['bat', 'hoops', 'tennis', 'derby', 'trail', 'race']
RACES = ['derby', 'trail', 'race']   # the scrolling-road games, MINI_DERBY on
CHAL_IDS = ['flies', 'bus', 'taps', 'lamps', 'melons', 'tenk', 'quiz', 'rats', 'lures', 'ghosts', 'cleanup', 'crabs', 'trolley', 'murals']
RADII = [30, 64, 76, 88, 92, 96, 108, 120]   # stage 13d, the web's radii doubled for 32 px cells (the last capped): windows, night, dark room, brazier, torch, lamp, night+lantern, dark+lantern


# stage 15a: the bus map. Three letters a neighbourhood (the web game's SHORT names won't fit a 28-column box).
OW_CODE = {'ow:-1,-1': 'RCE', 'ow:0,-1': 'BRY', 'ow:1,-1': 'GIN', 'ow:2,-1': 'VCU',
           'ow:-1,0': 'ASH', 'ow:0,0': 'SCT', 'ow:1,0': 'BRD', 'ow:2,0': 'JWD', 'ow:3,0': 'CHH', 'ow:4,0': 'CHM',
           'ow:0,1': 'CAR', 'ow:1,1': 'FAN', 'ow:2,1': 'CAP', 'ow:3,1': 'SHK', 'ow:4,1': 'CNL',
           'ow:-1,2': 'TXB', 'ow:0,2': 'BYR', 'ow:1,2': 'HOL', 'ow:2,2': 'BEL', 'ow:3,2': 'RCK',
           'ow:0,3': 'PNY', 'ow:1,3': 'FHP', 'ow:2,3': 'MAN', 'ow:3,3': 'ANC'}
SOLID_WEB = 'TBCwrxfWPMLHjJcoYGQVhOZ%bUg~XRliaquyte_+z1'
# web goalScene(), in the order of the ROM's goalStep()
GOAL_MAPS = ['ow:2,1', 'ow:2,2', 'ow:1,2', 'ow:3,1', 'ow:0,2', 'ow:1,3', 'ow:1,1', 'ow:0,1', 'ow:2,2', 'ow:0,1',
             'ow:3,0', 'ow:1,2', 'ow:1,-1', 'ow:3,3', 'ow:0,2']
GOAL_TEXT = ['Talk to the archivist beside the Capitol.',
             'Cross the footbridge south of Capitol Square to the Belle Isle quarry.',
             'Blast the rubble off the pyramid door in Hollywood Cemetery.',
             'Find the Poe Museum cellar in Shockoe Bottom.',
             'Climb the Carillon in Byrd Park.',
             'Paddle south to Forest Hill Park and look for the Carillon key.',
             'Someone hungry in the Fan might trade for that watermelon.',
             'The organist at the Byrd Theatre would love that sheet music.',
             'The kayaker on Belle Isle wants that river map.',
             'Ask the Carillon caretaker in Byrd Park, then visit the melon vendor in Carytown.',
             'Take all four keystones to the tunnel on Church Hill.',
             'Explore Tredegar Iron Works, in the corner of Hollywood Cemetery.',
             'Explore the conservatory at Lewis Ginter Botanical Garden, north of Bryan Park.',
             "Help the river historian at Ancarrow's Landing rebuild a bateau.",
             'Count frogs for the naturalist in Byrd Park on a rainy day.',
             "You've done everything the story asks. Explore, find secrets, and collect it all!"]


# stage 15c: food (web FOODS: name, hearts), the order of the ROM's foodN[]
FOOD_TXT = [('Carytown Cupcake', 'One heart back, and a spring in your step.'), ('Ham Biscuit', 'Three hearts back.'),
            ('Brunswick Stew', 'Every heart back, and it toughens you up for a while.'), ('Rainbow Cookie', 'One heart back.'),
            ("Sally Bell's Box Lunch", 'Four hearts back.')]
LETTERS = [('The Archivist', 'The journal you finished is in the Library of Virginia now. Your name is on the first page.'),
           ('The Historian', 'Heard you quieted Tredegar. The old ironworkers would have bought you a round.'),
           ('The River Historian', 'The bateau floated on her first try. Come see her on the James!'),
           ('The Naturalist', 'Final frog count: 112. You found five of them. Thank you!'),
           ('The Derby Kid', 'Your gold time is still on the chalkboard on Libby Hill. Nobody has beaten it.'),
           ('The Curator', 'The three paintings you found are hanging in our front window.')]
TIPS = ['Move with the control pad.', 'Walk up to the archivist beside the Capitol and press A to talk.',
        'Press A away from people to swing your paddle. Hold it, then let go, to spin.',
        'Press B to use the item on B. Right now that is your lantern.',
        'Press START for your items, the quest log, your journal and the bus map.',
        "In the quest log, 'What next?' tells you where the story goes. On the bus map, the ! marks it."]


# stage 15d: web ACH, the order of the ROM's award bits
AWARDS = [('First Light', 'Get the gas lantern'), ('Keystone Keeper', 'Find all four keystones'), ('Fog Lifter', 'Beat the thing in the tunnel'),
          ('Iron Will', 'Beat the Iron Foreman'), ('Green Thumb', 'Beat the Titan Arum'), ('City Pinned', 'Win all 14 neighborhood pins'),
          ('Local Historian', 'Fill the whole journal'), ('Card Shark', 'Collect all 12 landmark cards'), ('Angler', 'Catch all five kinds of fish'),
          ('Boat Builder', 'Rebuild the bateau'), ('Frog Counter', 'Finish the frog count'), ('Whole Heart', 'Find all eight heart pieces'),
          ('Night Watch', 'Beat 25 foes after dark'), ('Deep Pockets', 'Carry 999 coins'), ('Speedrunner', 'Beat the game in under an hour'),
          ('Again!', 'Beat New Game+'), ('Secret Keeper', 'Find every hidden stash'), ('Slugger', 'Hit 3 homers in one round'),
          ('Pinball Wizard', 'Score 8,000 at pinball'), ('Derby Champ', 'Win gold in the derby'), ('Good Dog', 'Adopt a dog from the shelter'),
          ('Shutterbug', 'Photograph every landmark'), ('Home Cook', 'Cook all three recipes'), ('Trail Blazer', 'Win gold on the Capital Trail'),
          ('Art Walk', "Find the curator's paintings")]


def travel_texts(lore):
    """jour.txt: the journal's stories, then the quest log's hints. Offsets as TXJ_* defines."""
    blob, defs = bytearray(), []
    def add(name, title, pages):
        defs.append(f'#define TXJ_{name} {len(blob)}')
        blob.extend(encode_text(title, pages))
    for k, l in enumerate(lore): add(f'LORE{k}', l['title'], [ascii_text(l.get('story') or l['quote'])])
    for k, t in enumerate(GOAL_TEXT): add(f'GOAL{k}', 'What next?', [t])
    # stage 15c: stashes, the basket, cooking, home
    add('SECRET', 'Hidden Stash', ['A hidden stash! 25 coins.'])
    add('BASKET0', 'Picnic Basket', ['The basket is empty. Buy food at the 17th Street Market or cook at home.'])
    for k, (nm, what) in enumerate(FOOD_TXT): add(f'EAT{k}', nm, ['Mmm. ' + nm + '! ' + what])
    add('STOVE', 'Stove', ['The stove is warm.', 'Recipes: ham + flour = Ham Biscuit. Tomato + ham = Brunswick Stew. Flour + sugar = Cupcake.'])
    for k, nm in enumerate(['Ham Biscuit', 'Brunswick Stew', 'Carytown Cupcake']): add(f'COOK{k}', 'Stove', [f'You cooked a {nm}! Into the picnic basket it goes.'])
    add('NOBASKET', 'Stove', ["You'll want a picnic basket to carry what you cook. The 17th Street Market sells them."])
    add('BED', 'Your Bed', ['Your own bed. Rest until...'])
    add('RESTED', 'Your Bed', ['You wake up rested. Hearts full.'])
    add('NOMAIL', 'Mail', ["No mail yet. Help people around town and they'll write."])
    for k, (who, what) in enumerate(LETTERS): add(f'MAIL{k}', 'Mail', [f'From {who}: "{what}"'])
    for k in range(8): add(f'SHELF{k}', 'Trophy Shelf', ['Your trophy shelf holds ' + str(k) + ' of 7 boss trophies.' if k else 'An empty shelf, waiting for trophies.'])
    add('PIANO', 'Upright Piano', ['You play a little tune.'])
    add('FIREFLY', 'Fireflies', ['Ten fireflies! You let them all go.'])
    for k, t in enumerate(TIPS): add(f'TIP{k}', f'Tip {k + 1}/{len(TIPS)}', [t])
    add('PAINT', 'A Painting', ["One of the curator's missing paintings!"])
    from ui_es import AWARD_ES
    for k, (nm, desc) in enumerate(AWARDS):
        es = AWARD_ES.get(nm)
        if es: ESX_DICT[nm + '! ' + desc + '.'] = (es[0] if es[0].endswith('!') else '¡' + es[0] + '!') + ' ' + es[1] + '.'
        add(f'AW{k}', 'Award', [nm + '! ' + desc + '.'])
    add('BUSIN', 'GRTC Pulse', ['Head back outside to catch a bus.'])
    add('BUSNEW', 'GRTC Pulse', ["You haven't been there yet."])
    J = lambda a: ', '.join(map(str, a))
    defs += [f'static const u16 eatTxt[{len(FOOD_TXT)}] = {{{J(f"TXJ_EAT{k}" for k in range(len(FOOD_TXT)))}}};',
             f'static const u16 mailTxt[{len(LETTERS)}] = {{{J(f"TXJ_MAIL{k}" for k in range(len(LETTERS)))}}};',
             f'static const u16 shelfTxt[8] = {{{J(f"TXJ_SHELF{k}" for k in range(8))}}};',
             f'static const u16 tipTxt[{len(TIPS)}] = {{{J(f"TXJ_TIP{k}" for k in range(len(TIPS)))}}};', f'#define TIP_COUNT {len(TIPS)}',
             f'static const u16 cookTxt[3] = {{TXJ_COOK0, TXJ_COOK1, TXJ_COOK2}};',
             f'#define AWARD_COUNT {len(AWARDS)}', f'static const u16 awTxtOfs[{len(AWARDS)}] = {{{J(f"TXJ_AW{k}" for k in range(len(AWARDS)))}}};',
             'static const char *const awardName[%d] = {%s};' % (len(AWARDS), ', '.join('"%s"' % ascii_text(a[0]).upper() for a in AWARDS))]
    defs += [f'static const u16 loreStory[{len(lore)}] = {{{J(f"TXJ_LORE{k}" for k in range(len(lore)))}}};',
             f'static const u16 goalTxt[{len(GOAL_TEXT)}] = {{{J(f"TXJ_GOAL{k}" for k in range(len(GOAL_TEXT)))}}};']
    return None, defs, bytes(blob)


def travel_tables(maps, index_of):
    """Per outdoor map: its place on the bus map, its code and full name, and where the bus leaves you
    (web arrivalFor: the open cell nearest the middle with at least three open sides)."""
    ow = [m for m in maps if m['ow']]
    idx = [255] * len(maps)
    ax, ay, arx, ary, codes, names = [], [], [], [], [], []
    for k, m in enumerate(ow):
        idx[index_of[m['id']]] = k
        g, w, h = m['grid'], m['w'], m['h']
        cx, cy, best = w >> 1, h >> 1, None
        ok = lambda x, y: g[y][x] not in SOLID_WEB and g[y][x] not in 'DE~#'
        for y in range(2, h - 2):
            for x in range(2, w - 2):
                if not ok(x, y): continue
                if sum(1 for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if g[y + b][x + a] not in SOLID_WEB) < 3: continue
                d = abs(x - cx) + abs(y - cy)
                if best is None or d < best[0]: best = (d, x, y)
        bx, by = (best[1], best[2]) if best else (cx, cy)
        ax.append(m['ax'] + 1); ay.append(m['ay'] + 1); arx.append(bx); ary.append(by)
        codes.append(OW_CODE.get(m['id'], m['name'][:3].upper()))
        nm = ascii_text(m['name']); names.append(nm if len(nm) <= 26 else nm[:24] + '..')
    J = lambda a: ', '.join(map(str, a))
    return [f'#define OW_COUNT {len(ow)}',
            f'static const u8 owIdx[MAP_COUNT] = {{{J(idx)}}};  /* outdoor number of each map, 255 indoors */',
            f'static const u8 owMap[{len(ow)}] = {{{J(index_of[m["id"]] for m in ow)}}};',
            f'static const u8 owCol[{len(ow)}] = {{{J(ax)}}};  /* bus map column 0-5, row 0-4 */',
            f'static const u8 owRow[{len(ow)}] = {{{J(ay)}}};',
            f'static const u8 owArrX[{len(ow)}] = {{{J(arx)}}};  /* where the bus leaves you (cell) */',
            f'static const u8 owArrY[{len(ow)}] = {{{J(ary)}}};',
            'static const char *const owCode[%d] = {%s};' % (len(ow), ', '.join(f'"{c}"' for c in codes)),
            'static const char *const owName[%d] = {%s};' % (len(ow), ', '.join('"%s"' % n.replace('"', "'") for n in names)),
            f'static const u8 goalOw[{len(GOAL_MAPS)}] = {{{J(idx[index_of[g_]] for g_ in GOAL_MAPS)}}};',
            f'#define MAP_TREDEGAR_BOSS {index_of["tredegar:0,0"]}', f'#define MAP_CONSERV_BOSS {index_of["conserv:0,0"]}']


FURN_BOX = [(5, 4, 9, 6), (1, 0, 1, 2), (2, 3, 3, 5), (13, 3, 14, 5)]   # stage 15c: rug, fern, fish tank, piano (the shop's order)
FURN_PATCH, FURN_MAP = [], []


def light_tables(maps):
    """Per map light sources (pixel x/2, y/2, kind 0 torch 1 lamp 2 window) and circle half-widths per radius."""
    import math
    out, data, offs = [], [], []
    for m in maps:
        offs.append(len(data) // 3)
        L = m.get('lights') or {}
        church = m['id'] == 'ow:3,0'          # web litLamp: Church Hill's lamps stay dark until the Lamplighter's challenge is won (kind 3)
        for kind, pts in ((0, L.get('torches', [])), (3 if church else 1, L.get('lamps', [])), (2, L.get('wins', []))):
            for x, y in pts:
                data += [min(255, int(x) // 2), min(255, int(y) // 2), kind]
    offs.append(len(data) // 3)
    out.append('static const u16 lightOff[%d] = {%s};' % (len(offs), ', '.join(map(str, offs))))
    out.append('static const u8 lightData[%d] = {%s};' % (max(1, len(data)), ', '.join(map(str, data or [0]))))
    for r in RADII:
        out.append('static const u8 hw%d[%d] = {%s};' % (r, r + 1, ', '.join(str(int(math.sqrt(r * r - d * d))) for d in range(r + 1))))
    return out


LIT_AREAS = {'bank', 'byrd', 'capitol', 'vmfa', 'taproom', 'tearoom', 'hippo', 'stjohn', 'shop', 'rowhouse', 'station',
             'mansion', 'boathouse', 'studio'}   # web maps with lit:true (the Conservatory is lit but plays the dungeon song)
TRADE = {'none': 0, 'melon': 1, 'music': 2, 'rivermap': 3, 'kayak': 4, 'bib': 5, 'shoes': 6, 'parts': 7, 'bateau': 8, 'frogs': 9, 'maymont': 10}


DOGNAMES = ['BISCUIT', 'JAMES', 'PEANUT', 'ROSIE']
# stage 15c (web life.js / rva.js TALK): code, then the texts the ROM picks from
SPECIAL_TALK = {
    'shelter': (20, [[f'{d} is yours! {d} will follow you, sniff out hidden stashes, chase small pests and dig up treats now and then.'] for d in DOGNAMES] +
                [['How is your dog doing?', 'Dogs love the parks along the river.']]),
    'sallybell': (21, [['Box lunches, made fresh every morning since the 1920s. One is 6 coins. Want one?'],
                       ['Tied up with string, right into the basket.'], ["You'll need 6 coins for a box lunch."]]),
    'bellhop': (22, [["Old Pompey, we call him. He seems happy. He doesn't eat guests.", 'Mostly he just likes the warm marble.']]),
    'tomato': (23, [["It's tomato festival month! Hanover tomatoes, the best in the world.", 'Take three, on the house. Brunswick stew needs a tomato.'],
                    ['Enjoy those tomatoes!', "Salt, pepper, white bread and mayo. That's all a Hanover tomato needs."]]),
    'curator': (25, [["Disaster! Three paintings for tonight's show went missing on the way over.", 'Two must be somewhere on Broad Street, and one blew over to Jackson Ward. Find them before the night is over?'],
                     ['You found all three! I can hang the show tonight after all.', 'Please, take 50 coins. And come back next First Friday.'],
                     ['Welcome back! Those three paintings are the talk of the art walk.'],
                     ['Any luck with the paintings? Two on Broad Street, one over in Jackson Ward.']]),
    'festival': (24, [['Welcome to the Richmond Folk Festival!', "Bands from all over the world, right here on Brown's Island. And it's free!", 'Here, festival money. 30 coins. Go get a funnel cake.'],
                      ['Welcome to Dominion Riverrock!', 'Climbing, kayaking, dogs leaping into pools, and bands at night.', 'Here, festival money. 30 coins. Go get a funnel cake.'],
                      ['Enjoy the Folk Festival!', 'The stage runs till late. Listen for it all over downtown.'],
                      ['Enjoy Riverrock!', 'The stage runs till late. Listen for it all over downtown.']]),
}


def paint_spots(maps, world, index_of):
    """Stage 15d: where the curator's paintings lie: two on Broad Street, one in Jackson Ward (open cells you can
    walk to, away from people; the web game picks them at random, the ROM keeps them fixed). tx, ty a painting."""
    out = []
    for mid, n in (('ow:1,0', 2), ('ow:2,0', 1)):
        m = next(x for x in maps if x['id'] == mid)
        g, w, h = m['grid'], m['w'], m['h']
        busy = {(q['tx'], q['ty']) for q in world[mid].get('npcs', [])}
        cells = [(x, y) for y in range(3, h - 3) for x in range(3, w - 3) if g[y][x] in 's.p' and (x, y) not in busy and
                 all(g[y + b][x + a] not in SOLID_WEB for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for k in range(n):
            c = cells[(len(cells) * (2 * k + 1)) // (2 * n + 1)]
            out += list(c)
    return out


def secret_cells(maps, world):
    """Stage 15c (web placeSecrets): one hidden stash per neighbourhood, on an open cell you can walk to from the
    edges or a door, next to a tree, bush or rock, away from people and pickups."""
    out = []
    for m in maps:
        if not m['ow']: continue
        g, w, h = m['grid'], m['w'], m['h']
        ok = lambda x, y: 0 <= x < w and 0 <= y < h and g[y][x] not in SOLID_WEB and g[y][x] not in 'DE~#'
        seen, q = set(), []
        for y in range(h):
            for x in range(w):
                if (y == 0 or x == 0 or y == h - 1 or x == w - 1) and ok(x, y): seen.add((x, y)); q.append((x, y))
        for d in m.get('doors') or []:
            r = tuple(d['ret'])
            if ok(*r): seen.add(r); q.append(r)
        while q:
            x, y = q.pop()
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + a, y + b) not in seen and ok(x + a, y + b): seen.add((x + a, y + b)); q.append((x + a, y + b))
        busy = {(n['tx'], n['ty']) for n in world[m['id']].get('npcs', [])} | {tuple(sp) for sp in m.get('spots') or []}
        busy |= {(pk['x'] // 16, pk['y'] // 16) for pk in m.get('pickups') or []}
        cands = sorted(c for c in seen if c not in busy and 1 < c[0] < w - 2 and 1 < c[1] < h - 2 and
                       any(g[c[1] + b][c[0] + a] in 'Tbr' for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))))
        if not cands: out.append((255, 255)); continue
        k = sum(ord(ch) * (i + 7) for i, ch in enumerate(m['id'])) % len(cands)
        out.append(cands[k])
    return out


def build_world(w, extra_texts=()):
    """Per-map blob: read grid, NPC records, text offset table, texts (see WLD_* in maps.h)."""
    texts, tindex = [], {}

    def text_id(title, pages):
        k = (title, tuple(pages))
        if k not in tindex:
            tindex[k] = len(texts); texts.append(encode_text(title, pages))
        return tindex[k]

    grid = bytearray(704)
    lore_refs = []   # (text id, lore id): reading it adds the story to your journal (for the history quiz)
    for r in w['reads']:
        if r['title'] == 'Penny Arcade':   # the Stone House machines: Stone House pinball (web play.js '!arcade')
            r = dict(r, title='Stone House Arcade', pages=['A pinball machine called RIVER CITY RAMBLE. One coin a game.'])
            tid = text_id(r['title'], r['pages'])
            ARCADE.add((w['_map'], tid))
        tid = text_id(r['title'], r['pages'])
        grid[r['ty'] * 32 + r['tx']] = tid + 1
        if r.get('lore'): lore_refs.append((tid, r['lore']))
    npcs = w['npcs'][:MAX_NPCS]
    recs = bytearray()
    for k, n in enumerate(npcs):
        first = len(texts)
        for t in n['talks']:  # each talk gets its own entry, in order
            texts.append(encode_text(n['who'], t))
        shop = {'shop': 1, 'market': 2}.get(n.get('shop'), 0)
        gift_talk, gift_item = 255, 0
        for t_, item in n.get('gifts') or []:
            if item in GIFT_ITEMS:
                gift_talk, gift_item = t_, GIFT_ITEMS.index(item) + 1
        # trading quest: what this person wants, what they say, what they give
        q_need, q_text, q_give = 255, 0, 0
        for q in n.get('quest') or []:
            q_need, q_give = TRADE[q['need']], TRADE[q['give']]
            q_text = len(texts)
            texts.append(encode_text(n['who'], q['pages']))
            if q.get('after'):   # the historian afterwards: the next text
                texts.append(encode_text(n['who'], q['after']))
        # stage 15c: people with something of their own to do (q_need 20 and up; their texts from q_text on)
        if n.get('talk') in SPECIAL_TALK:
            q_need, q_text = SPECIAL_TALK[n['talk']][0], len(texts)
            for pg in SPECIAL_TALK[n['talk']][1]: texts.append(encode_text(n['who'], pg))
        # coming back with the bottle empty or the balls low (the Brewer, the Ballplayer)
        refill = 255
        if n.get('refill'):
            refill = len(texts)
            texts.append(encode_text(n['who'], n['refill']['pages']))
        chal = CHAL_IDS.index(n['chal']) + 1 if n.get('chal') else 0
        # a minigame they run (only the ones built so far), and how they offer it
        mini, mini_text = 0, 0
        if n.get('mini') in MINI_BUILT and n.get('miniText'):
            mini, mini_text = MINIS.index(n['mini']) + 1, len(texts)
            texts.append(encode_text(n['who'], n['miniText']))
        recs += bytes((n['tx'], n['ty'], first, len(n['talks']), (k + 1) | (0x80 if n.get('wander') else 0), shop, gift_talk, gift_item, q_need, q_text, q_give, refill, chal, mini, mini_text))
    extra_ids = []
    for title, pages in extra_texts:
        extra_ids.append(text_id(title, pages))
    if len(texts) > 255: raise SystemExit('too many texts in one map')
    if len(w['npcs']) > MAX_NPCS: raise SystemExit(f"{len(w['npcs'])} NPCs, over {MAX_NPCS}")
    head = bytearray(WLD_TOFS + 2 * len(texts))
    head[:704] = grid
    head[WLD_NNPC], head[WLD_NTXT] = len(npcs), len(texts)
    head[WLD_NPCS:WLD_NPCS + len(recs)] = recs
    off = len(head)
    for i, t in enumerate(texts):
        head[WLD_TOFS + 2 * i] = off & 0xFF; head[WLD_TOFS + 2 * i + 1] = off >> 8
        off += len(t)
    return bytes(head) + b''.join(texts), npcs, extra_ids, lore_refs


def sprite_palette(colors):
    return bgr555((0, 0, 0)) + b''.join(bgr555(c) for c in colors) + bgr555((0, 0, 0)) * (15 - len(colors))


NPC_FRAME_BYTES = 256      # one 16x32 frame: two 128-byte chunks (OBJ tiles 32+4k and 48+4k)
NPC_FRAMES = 9


def frame_chunks(im, colors):
    """A 16x32 frame as the two 128-byte chunks the ROM streams (as for the hero)."""
    px = im.load()
    def t(x0, y0):
        return tile4bpp([nearest(c15(px[x0 + x, y0 + y]), colors) + 1 if px[x0 + x, y0 + y][3] > 0 else 0
                         for y in range(8) for x in range(8)])
    return t(0, 0) + t(8, 0) + t(0, 16) + t(8, 16) + t(0, 8) + t(8, 8) + t(0, 24) + t(8, 24)


def convert_npcs(exp, npcs):
    """Stage 12: townspeople at 16x32 in the hero's style (tools/art/hero32.py), nine frames each, streamed by the
    ROM a frame at a time; one palette each."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'art'))
    import hero32
    out, pals = b'', b''
    for n in npcs:
        fs = hero32.person(n['look'])
        colors = sorted({c15(p) for f in fs for p in f.getdata() if p[3] > 0})[:15]
        pals += sprite_palette(colors)
        for f in fs: out += frame_chunks(f, colors)
    pals += bytes(32) * (MAX_NPCS - len(npcs))
    return out or bytes(NPC_FRAME_BYTES), pals[:MAX_NPCS * 32]   # (an empty file can't be included)


def tile2bpp(idx):
    out = bytearray(16)
    for y in range(8):
        for x in range(8):
            v = idx[y * 8 + x]; bit = 7 - x
            if v & 1: out[y * 2] |= 1 << bit
            if v & 2: out[y * 2 + 1] |= 1 << bit
    return bytes(out)


def convert_font(path):
    """BG3 2bpp (stage 12): tile 0 transparent, 1-96 the glyphs, 97-105 the window frame and the more-arrow.
    Colours: 1 fill, 2 shadow, 3 ink. A glyph's shadow falls one pixel down and right, which also opens a dark row
    between lines. Gold text is the same tiles on text palette 1 (FONT_GOLD carries the palette bit)."""
    im = Image.open(path).convert('L'); px = im.load()
    tiles = [bytes(16)]
    for i in range(96):
        gx, gy = (i % 16) * 8, (i // 16) * 8
        ink = lambda x, y: 0 <= x < 8 and 0 <= y < 8 and px[gx + x, gy + y] > 127
        tiles.append(tile2bpp([3 if ink(x, y) else 2 if ink(x - 1, y - 1) or ink(x, y - 1) and y == 7 else 1
                               for y in range(8) for x in range(8)]))

    def frame(fn):
        return tile2bpp([fn(x, y) for y in range(8) for x in range(8)])
    # a bevelled frame: a dark outline, two rows of white, a dark inner shadow, then the fill; corners rounded
    BAND = {0: 2, 1: 3, 2: 3, 3: 2}
    def edge(x, y, top, bot, left, right):
        d = min([v for v, on in ((y, top), (7 - y, bot), (x, left), (7 - x, right)) if on] + [9])
        return BAND.get(d, 1)
    def corner(top, left):
        def fn(x, y):
            cx, cy = (x if left else 7 - x), (y if top else 7 - y)
            if cx + cy < 2: return 0
            d = min(cx, cy)
            if cx + cy == 2: return 2
            return BAND.get(d, 1) if d < 4 else 1
        return fn
    more = lambda x, y: 3 if (2 <= y <= 5 and abs(x - 3.5) <= (5 - y)) else 2 if (3 <= y <= 6 and abs(x - 4.5) <= (6 - y)) else 1
    tiles += [frame(corner(True, True)), frame(lambda x, y: edge(x, y, 1, 0, 0, 0)), frame(corner(True, False)),
              frame(lambda x, y: edge(x, y, 0, 0, 1, 0)), frame(lambda x, y: edge(x, y, 0, 0, 0, 1)),
              frame(corner(False, True)), frame(lambda x, y: edge(x, y, 0, 1, 0, 0)), frame(corner(False, False)),
              frame(more)]
    # stage 15e: á é í ó ú ñ ü from their plain letters with a mark in the two empty rows on top; ¿ ¡ upside down
    def glyph(ch, mark=None, flip=False):
        i = ord(ch) - 32; gx, gy = (i % 16) * 8, (i // 16) * 8
        on = [[px[gx + x, gy + y] > 127 for x in range(8)] for y in range(8)]
        if flip: on = [r for r in on[6::-1]] + [on[7]]
        if mark:
            for y in (0, 1): on[y] = [False] * 8
            for x, y in mark: on[y][x] = True
        ink = lambda x, y: 0 <= x < 8 and 0 <= y < 8 and on[y][x]
        return tile2bpp([3 if ink(x, y) else 2 if ink(x - 1, y - 1) or ink(x, y - 1) and y == 7 else 1 for y in range(8) for x in range(8)])
    acute, tilde, dots = [(4, 0), (3, 1)], [(1, 1), (2, 0), (3, 1), (4, 1), (5, 0)], [(1, 0), (5, 0)]
    tiles += [glyph('a', acute), glyph('e', acute), glyph('i', [(3, 0), (2, 1)]), glyph('o', acute), glyph('u', acute),
              glyph('n', tilde), glyph('u', dots), glyph('?', flip=True), glyph('!', flip=True)]
    return b''.join(tiles)


# ---------- Stage 3: combat art ----------
ENEMY_TYPES = ['rat', 'squirrel', 'goose', 'scooter', 'crab', 'bat', 'ghost']
ENEMY_HP = [1, 1, 2, 2, 2, 1, 2]          # HPS in the web game
ENEMY_FRAME_OF = [0, 1, 2, 3, 4, 5, 7]    # bat animates between frames 5 and 6
OBJ_ENEMY, OBJ_PADDLE, OBJ_HUD = 64, 160, 224   # enemies: 64-127 since stage 12 (two frames each)
HUD_HEART, HUD_HALF, HUD_EMPTY, HUD_COIN, HUD_DIGIT = 0, 1, 2, 3, 5


def obj_tile_of_frame(base, i):
    """16x16 frame i in a 16-tile-wide OBJ sheet starting at tile `base` (a multiple of 32)."""
    return base + (i // 8) * 32 + (i % 8) * 2


def pack_sprite_palettes(sets, n):
    pals, which = [], []
    for st_ in sets:
        best = None
        for i, p in enumerate(pals):
            if len(p | st_) <= 15 and (best is None or len(p | st_) < len(pals[best] | st_)):
                best = i
        if best is None:
            if len(pals) == n: raise SystemExit('sprite colours do not fit')
            pals.append(set()); best = len(pals) - 1
        pals[best] |= st_
        which.append(best)
    return [sorted(p) for p in pals], which


PADDLE2 = []   # 16 angles x 16 tiles: rows of four (see paddleVBlank)


def convert_combat(exp):
    """OBJ tiles 128-255 (enemies, paddle angles, HUD) and sprite palettes 5-7."""
    d = os.path.join(exp, 'combat')
    sheet = [bytes(32)] * 128   # tiles 128..255
    def put16(tile, idx16):      # idx16: 256 palette indices for a 16x16 frame
        for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            sheet[tile - 128 + qy * 16 + qx] = tile4bpp([idx16[(qy * 8 + y) * 16 + qx * 8 + x] for y in range(8) for x in range(8)])

    # Stage 12: the SNES edition's own enemies (tools/art/enemies.py), two frames a type, at OBJ tiles 64-127
    en = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'art', 'enemies.png')).convert('RGBA')
    nfr = en.width // 16
    frames = [[en.getpixel((i * 16 + x, y)) for y in range(16) for x in range(16)] for i in range(nfr)]
    # two palettes as drawn: warm (rat, squirrel, scooter, crab) and cool (goose, bat, ghost)
    ewhich = [0 if ENEMY_TYPES[i // 2] in ('rat', 'squirrel', 'scooter', 'crab') else 1 for i in range(nfr)]
    epals = [sorted(set().union(*[{c15(p) for p in f if p[3]} for i, f in enumerate(frames) if ewhich[i] == w])) for w in (0, 1)]
    # the frog (an item, caught in the rain) borrows an enemy palette: give the cool one its greens
    icons = Image.open(os.path.join(d, 'icons.png')).convert('RGBA')
    fi = 19   # 'frog' in convert_items' icon order
    greens = sorted({c15(q) for q in icons.crop((fi * 16, 0, fi * 16 + 16, 16)).getdata() if q[3] > 96} - set(epals[1]),
                    key=lambda c: -sum(1 for q in icons.crop((fi * 16, 0, fi * 16 + 16, 16)).getdata() if q[3] > 96 and c15(q) == c))
    epals[1] = sorted(set(epals[1]) | set(greens[:15 - len(epals[1])]))
    if max(map(len, epals)) > 15: raise SystemExit(f'enemy palettes: {list(map(len, epals))} colours')
    esheet = [bytes(32)] * 64
    for i, f in enumerate(frames):
        pal = epals[ewhich[i]]
        idx16 = [pal.index(c15(p)) + 1 if p[3] else 0 for p in f]
        t0 = obj_tile_of_frame(0, i)
        for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            esheet[t0 + qy * 16 + qx] = tile4bpp([idx16[(qy * 8 + y) * 16 + qx * 8 + x] for y in range(8) for x in range(8)])
    global ENEMY_CHR
    ENEMY_CHR = b''.join(esheet)

    # Palette 7: paddle, hearts, coins, digits.
    pd = Image.open(os.path.join(d, 'paddles.png')).convert('RGBA')
    hud = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'art', 'hud8.png')).convert('RGBA')   # stage 12: tools/art/hud.py
    p7 = sorted({c15(p) for im in (pd, hud) for p in im.getdata() if p[3]} | {(0, 0, 0), (31, 31, 31)})
    if len(p7) > 15: raise SystemExit(f'palette 7 has {len(p7)} colours')
    ix = lambda p: p7.index(c15(p)) + 1 if p[3] else 0

    pad_ox, pad_oy = [], []
    for a in range(16):
        crop = pd.crop((a * 40, 0, a * 40 + 40, 40))
        bb = crop.getbbox()
        x0, y0, x1, y1 = bb
        # Hero centre is (20, 23). If wider than 16, trim the end nearest the hand.
        if x1 - x0 > 16:
            x0, x1 = (x1 - 16, x1) if (x0 + x1) / 2 > 20 else (x0, x0 + 16)
        if y1 - y0 > 16:
            y0, y1 = (y1 - 16, y1) if (y0 + y1) / 2 > 20 else (y0, y0 + 16)
        x0 -= (16 - (x1 - x0)) // 2; y0 -= (16 - (y1 - y0)) // 2
        px_ = [crop.getpixel((x0 + x, y0 + y)) if 0 <= x0 + x < 40 and 0 <= y0 + y < 40 else (0, 0, 0, 0)
               for y in range(16) for x in range(16)]
        put16(obj_tile_of_frame(OBJ_PADDLE, a), [ix(p) for p in px_])
        # stage 13c: the paddle at 32 px (Scale2x), streamed into tiles 160-163, 176-179, 192-195, 208-211 as it turns
        one = Image.new('RGBA', (16, 16)); one.putdata(px_)
        big = scale2x_rgba(one)
        for ty_ in range(4):
            for tx_ in range(4):
                PADDLE2.append(tile4bpp([ix(big.getpixel((tx_ * 8 + x, ty_ * 8 + y))) for y in range(8) for x in range(8)]))
        # stage 13c: the world is drawn twice as big, so the paddle swings twice as far out from the hero's middle
        # (screen (0, -2) from his position), where its hits land
        pad_ox.append(2 * (x0 + 8 - 20) - 8); pad_oy.append(2 * (y0 + 8 - 23) - 2 - 8)

    # 8x8 HUD tiles: heart, half heart, empty heart, coin x2, digits 0-9.
    def hud8(ox):
        return [[hud.getpixel((ox + x, y)) for x in range(8)] for y in range(8)]
    full, empty = hud8(0), hud8(8)
    half = [r[:3] + [r[3] if y < 6 else e[3]] + e[4:] for y, (r, e) in enumerate(zip(full, empty))]   # the left half lit
    coin0, coin1 = hud8(16), hud8(24)
    hud_tiles = [full, half, empty, coin0, coin1]
    font = Image.open(os.path.join(exp, 'font.png')).convert('L')
    white, black = (255, 255, 255, 255), (0, 0, 0, 255)
    for dgt in list(range(10)) + [-1]:     # digits, then '/' (challenge counts) at OBJ_HUD + 26
        ch = 16 + dgt if dgt >= 0 else 15
        gx, gy = (ch % 16) * 8, (ch // 16) * 8
        ink = [[font.getpixel((gx + x, gy + y)) > 127 for x in range(8)] for y in range(8)]
        t = []
        for y in range(8):
            row = []
            for x in range(8):
                if ink[y][x]: row.append(white)
                elif any(0 <= y + j < 8 and 0 <= x + i < 8 and ink[y + j][x + i] for j in (-1, 0, 1) for i in (-1, 0, 1)): row.append(black)
                else: row.append((0, 0, 0, 0))
            t.append(row)
        hud_tiles.append(t)
    slash = hud_tiles.pop()
    for i, t in enumerate(hud_tiles):
        sheet[OBJ_HUD - 128 + i] = tile4bpp([ix(p) for r in t for p in r])
    sheet[OBJ_HUD - 128 + 26] = tile4bpp([ix(p) for r in slash for p in r])
    # the fishing bobber (web drawBobber: 5x5, red over white), OBJ_HUD + 27
    K, Rd, Wh = (0x1a, 0x14, 0x23, 255), (0xe8, 0x30, 0x48, 255), (255, 255, 255, 255)
    bob = [[(0, 0, 0, 0)] * 8 for _ in range(8)]
    for y in range(5):
        for x in range(5): bob[y][x] = K
    for x in range(1, 4): bob[1][x] = Rd; bob[2][x] = Rd; bob[3][x] = Wh
    sheet[OBJ_HUD - 128 + 27] = tile4bpp([nearest(c15(p), p7) + 1 if p[3] else 0 for r in bob for p in r])
    # stage 15b: particles (web burst()): 4 px dots at 32 px scale, centred in the tile. 28 red, 29 white,
    # 30 a grey puff, 31 green (palette-6 indices: drawn with the cool enemy palette)
    def dot(ci, cr=None):
        t_ = [0] * 64
        for y in range(2, 6):
            for x in range(2, 6):
                if (x in (2, 5)) and (y in (2, 5)): continue
                t_[y * 8 + x] = ci if cr is None or (x, y) != (3, 3) else cr
        return tile4bpp(t_)
    p7i = lambda hx: nearest(hexc(hx), p7) + 1
    sheet[OBJ_HUD - 128 + 28] = dot(p7i('#e83048'), p7i('#f88098'))
    sheet[OBJ_HUD - 128 + 29] = dot(p7i('#f8f8f8'))
    sheet[OBJ_HUD - 128 + 30] = dot(p7i('#686878') if len(p7) < 15 else p7i('#584868'), p7i('#f8f8f8'))
    sheet[OBJ_HUD - 128 + 31] = dot(8, 3)   # palette 6 (convert_combat's order): #68b850 round a #287838 centre
    # stage 15c: the dog, Old Pompey and a firefly (tools/art/critters.py) in the empty tiles 128-159
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'art'))
    import critters
    cr = critters.sheet()
    for c in range(8):
        pal_ = epals[1] if 4 <= c <= 6 else p7          # the alligator in the cool enemy palette (6), the rest in 7
        idx = [(nearest(c15(q), pal_) + 1 if q[3] > 96 else 0) for q in
               (cr.getpixel((c * 16 + x, y)) for y in range(16) for x in range(16))]
        put16(128 + c * 2, idx)
    # spark shot x2, hook head, chain link (nearest palette-7 colours)
    sm = Image.open(os.path.join(d, 'small.png')).convert('RGBA')
    for i in range(11):
        idx = []
        for y in range(8):
            for x in range(8):
                p_ = sm.getpixel((i * 8 + x, y))
                idx.append(nearest(c15(p_), p7) + 1 if p_[3] else 0)
        sheet[OBJ_HUD - 128 + 15 + i] = tile4bpp(idx)

    p7x = item_palette(p7)
    pals = b''
    for i in range(2):
        pals += sprite_palette(epals[i]) if i < len(epals) else bytes(32)
    pals += sprite_palette(p7x)
    global TOWN_PAL
    TOWN_PAL = p7x
    items_chr, item_defs = convert_items(exp, p7x, epals)
    open(os.path.join(exp, '..', 'items.chr'), 'wb').write(items_chr)
    tables = ['/* Combat tables (generated). */',
              f'#define OBJ_ENEMY {OBJ_ENEMY}', f'#define OBJ_PADDLE {OBJ_PADDLE}', f'#define OBJ_HUD {OBJ_HUD}',
              f'#define HUD_HEART {OBJ_HUD + HUD_HEART}', f'#define HUD_HALF {OBJ_HUD + HUD_HALF}',
              f'#define HUD_EMPTY {OBJ_HUD + HUD_EMPTY}', f'#define HUD_COIN {OBJ_HUD + HUD_COIN}',
              f'#define HUD_DIGIT {OBJ_HUD + HUD_DIGIT}', '#define PAL_HUD 7',
              f'#define OBJ_SPARK {OBJ_HUD + 15}', f'#define OBJ_HOOK {OBJ_HUD + 17}', f'#define OBJ_CHAIN {OBJ_HUD + 18}',
              f'#define OBJ_ORB {OBJ_HUD + 19}', f'#define OBJ_REFL {OBJ_HUD + 20}', f'#define OBJ_FEATHER {OBJ_HUD + 21}', f'#define OBJ_RING {OBJ_HUD + 22}', f'#define OBJ_SEED {OBJ_HUD + 23}', f'#define OBJ_RAIN {OBJ_HUD + 24}', f'#define OBJ_SNOW {OBJ_HUD + 25}', f'#define HUD_SLASH {OBJ_HUD + 26}', f'#define HUD_BOBBER {OBJ_HUD + 27}', f'#define OBJ_PART {OBJ_HUD + 28}', '#define OBJ_DOG 128', '#define OBJ_GATOR 136', '#define OBJ_FLY 142', '#define OBJ_PAINT 143',
              f'#define ENEMY_TYPES {len(ENEMY_TYPES)}',
              '/* ' + ' '.join(f'{i}={t}' for i, t in enumerate(ENEMY_TYPES)) + ' */',
              f'static const u8 enemyHp[{len(ENEMY_TYPES)}] = {{{", ".join(map(str, ENEMY_HP))}}};',
              f'static const u16 enemyTile[{len(ENEMY_TYPES)}] = {{{", ".join(str(obj_tile_of_frame(OBJ_ENEMY, 2 * t)) for t in range(len(ENEMY_TYPES)))}}};   /* frame a; frame b is +2 */',
              f'static const u8 enemyPal[{len(ENEMY_TYPES)}] = {{{", ".join(str(5 + ewhich[2 * t]) for t in range(len(ENEMY_TYPES)))}}};',
              f'static const u16 paddleTile[16] = {{{", ".join(str(obj_tile_of_frame(OBJ_PADDLE, a)) for a in range(16))}}};',
              f'static const s16 paddleOx[16] = {{{", ".join(map(str, pad_ox))}}};',
              f'static const s16 paddleOy[16] = {{{", ".join(map(str, pad_oy))}}};']
    # Swing: angle goes base-1.1 .. base+1.1 rad over atk 14..6 (web drawPaddle); in 16ths of a turn.
    import math
    swing = []
    for atk in range(15):
        t = min(1, max(0, (14 - atk) / 8))
        swing.append(round((-1.1 + 2.2 * t) * 16 / (2 * math.pi)) % 16)
    spin = [round((1 - sp_ / 22) * 16) % 16 for sp_ in range(23)]
    tables += [f'static const u8 swingStep[15] = {{{", ".join(map(str, swing))}}};  /* by atk */',
               f'static const u8 spinStep[23] = {{{", ".join(map(str, spin))}}};   /* by spin */',
               '/* 0..63 -> sin * 64 */',
               'static const s8 sinTab[64] = {' + ', '.join(str(round(math.sin(i * 2 * math.pi / 64) * 64)) for i in range(64)) + '};']
    tables += item_defs
    return b''.join(sheet), pals, tables


# ---------- Stages 5-6: the second OBJ name table (tiles 256-511) ----------
# Tiles 256-351 (24 cells) hold items, loaded once: keg, hook, 4 keystones, heart container,
# lantern, explosion (2 frames x 4 cells), Gold-Bug, small key. Tiles 352+ hold the current boss,
# loaded in its room; only its non-empty cells take space.
ITEM_CELLS = {'keg': 0, 'hook': 1, 'granite': 2, 'iron': 3, 'brick': 4, 'bronze': 5, 'container': 6, 'lantern': 7,
              'boom': 8, 'bug': 16, 'key': 17, 'carkey': 18, 'piece': 19, 'block': 20, 'can': 21,
              'ball': 22, 'shoes': 23, 'bike': 24, 'bottle': 25, 'bib': 26, 'bikeside': 27, 'bikefront': 28, 'oar': 29, 'rod': 30, 'frog': 31}
ITEM_SHEET_CELLS = 30
BOSS_FIRST_CELL = 32   # row 4 of the second table (tile 128): bosses and town art load here
BOSSES = ['foreman', 'turtle', 'wraith', 'raven', 'bell', 'arum', 'vampire']          # boss type 1, 2, ...


def item_palette(p7):
    """Palette 7 plus three greys/blues for the hook and the granite and iron keystones."""
    return p7 + [hexc('#6c6e7a'), hexc('#a3a6ad'), hexc('#4d5f7a')][:15 - len(p7)]


def convert_items(exp, pal, epals=()):
    d = os.path.join(exp, 'combat')
    sheet = [bytes(32)] * ((ITEM_SHEET_CELLS + 7) // 8 * 32)   # whole rows of 8 cells; the boss loads over the rest later
    def put(cell, im, x0, y0, pal=pal):
        t = obj_tile_of_frame(0, cell)
        for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            idx = []
            for y in range(8):
                for x in range(8):
                    p_ = im.getpixel((x0 + qx * 8 + x, y0 + qy * 8 + y))
                    idx.append(nearest(c15(p_), pal) + 1 if p_[3] > 96 else 0)
            sheet[t + qy * 16 + qx] = tile4bpp(idx)
    icons = Image.open(os.path.join(d, 'icons.png')).convert('RGBA')
    frog_pal = 7
    for i, name in enumerate(['keg', 'hook', 'granite', 'iron', 'brick', 'bronze', 'lantern', 'bug', 'key', 'carkey', 'piece', 'can', 'ball', 'shoes', 'bike', 'bottle', 'bib', 'oar', 'rod', 'frog']):
        if name == 'frog' and epals:
            # palette 7 has no greens: the frog takes whichever enemy palette (5 or 6) suits it best
            px_ = [c15(q) for q in icons.crop((i * 16, 0, i * 16 + 16, 16)).getdata() if q[3] > 96]
            best = min(range(len(epals)), key=lambda k: sum(dist(c, epals[k][nearest(c, epals[k])]) for c in px_))
            put(ITEM_CELLS[name], icons, i * 16, 0, epals[best]); frog_pal = 5 + best
        else:
            put(ITEM_CELLS[name], icons, i * 16, 0)
    # the push block has its own palette (sprite palette 3, free in dungeon rooms)
    blk = Image.open(os.path.join(d, 'block.png')).convert('RGBA')
    bpal = sorted({c15(p_) for p_ in blk.getdata() if p_[3]})
    t = obj_tile_of_frame(0, ITEM_CELLS['block'])
    for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
        sheet[t + qy * 16 + qx] = tile4bpp([bpal.index(c15(blk.getpixel((qx * 8 + x, qy * 8 + y)))) + 1
            if blk.getpixel((qx * 8 + x, qy * 8 + y))[3] else 0 for y in range(8) for x in range(8)])
    open(os.path.join(exp, '..', 'block.pal'), 'wb').write(sprite_palette(bpal))
    bikes = Image.open(os.path.join(d, 'bikes.png')).convert('RGBA')
    put(ITEM_CELLS['bikeside'], bikes, 0, 0)
    put(ITEM_CELLS['bikefront'], bikes, 16, 0)
    put(ITEM_CELLS['container'], Image.open(os.path.join(d, 'container.png')).convert('RGBA'), 0, 0)
    boom = Image.open(os.path.join(d, 'boom.png')).convert('RGBA')
    for f in range(2):
        for k in range(4):
            put(ITEM_CELLS['boom'] + f * 4 + k, boom, f * 32 + (k % 2) * 16, (k // 2) * 16)
    defs = [f'#define OBJ_I_{n.upper()} {256 + obj_tile_of_frame(0, c)}' for n, c in ITEM_CELLS.items()] + [f'#define PAL_FROG {frog_pal}']
    defs.append('#define OBJ_I_KEYSTONE OBJ_I_GRANITE  /* +2 per keystone: granite, iron, brick, bronze */')
    return b''.join(sheet), defs


def convert_bosses(exp):
    d = os.path.join(exp, 'combat')
    blobs, pals, defs = [], [], []
    for bi, name in enumerate(BOSSES):
        im = Image.open(os.path.join(d, f'{name}.png')).convert('RGBA')
        nframes = im.width // 48
        pal = sorted({c15(p) for p in im.getdata() if p[3]})
        if len(pal) > 15: raise SystemExit(f'{name}: {len(pal)} colours')
        first = obj_tile_of_frame(0, BOSS_FIRST_CELL)      # tile offset of the boss area within the second table
        sheet = [bytes(32)] * (256 - first)
        tiles, seen = [], {}
        cell = BOSS_FIRST_CELL
        for f in range(nframes):
            for k in range(9):
                x0, y0 = f * 48 + (k % 3) * 16, (k // 3) * 16
                px_ = [im.getpixel((x0 + x, y0 + y)) for y in range(16) for x in range(16)]
                if not any(p[3] for p in px_):
                    tiles.append(0); continue
                key = tuple(c15(p) if p[3] else None for p in px_)
                if key in seen:     # the same 16x16 in another frame shares its cell
                    tiles.append(seen[key]); continue
                t = obj_tile_of_frame(0, cell)
                seen[key] = 256 + t
                cell += 1
                if t + 17 >= 256: raise SystemExit(f'{name}: too many sprite cells')
                for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                    sheet[t - first + qy * 16 + qx] = tile4bpp([pal.index(c15(p)) + 1 if p[3] else 0
                        for p in (px_[(qy * 8 + y) * 16 + qx * 8 + x] for y in range(8) for x in range(8))])
                tiles.append(256 + t)
        used = max((t - 256 - first for t in tiles if t), default=0) + 18
        blobs.append(b''.join(sheet[:used]))
        pals.append(sprite_palette(pal))
        defs.append('static const u16 boss%dTile[%d] = {%s};  /* %s: frame*9 + cell, 0 = empty */'
                    % (bi + 1, nframes * 9, ', '.join(map(str, tiles)), name))
    defs.append(f'#define VRAM_BOSS_OFS {obj_tile_of_frame(0, BOSS_FIRST_CELL) * 16}  /* words into the second OBJ table */')
    return blobs, pals, defs


def convert_boss_bg(exp):
    """Stage 13e: each boss at 96x96 (Scale2x of its 48x48 frames), drawn on BG2. Per boss: its distinct 8x8 tiles
    (loaded into the map's tile cache when the room loads) and, per frame, 144 bytes (12x12 tiles, row by row): 0 for
    empty, else the tile's number from 1. Colours are the boss's sprite palette, loaded as BG palette 7."""
    d = os.path.join(exp, 'combat')
    out = []
    for name in BOSSES:
        im = Image.open(os.path.join(d, f'{name}.png')).convert('RGBA')
        nframes = im.width // 48
        pal = sorted({c15(p) for p in im.getdata() if p[3]})
        big = scale2x_rgba(im)
        seen, chr_, mp = {}, [], bytearray()
        for f in range(nframes):
            for ty in range(12):
                for tx in range(12):
                    idx = tuple(pal.index(c15(p)) + 1 if p[3] else 0
                                for p in (big.getpixel((f * 96 + tx * 8 + x, ty * 8 + y)) for y in range(8) for x in range(8)))
                    if not any(idx): mp.append(0); continue
                    if idx not in seen:
                        seen[idx] = len(chr_) + 1
                        chr_.append(tile4bpp(list(idx)))
                    mp.append(seen[idx])
        if len(chr_) > 200: raise SystemExit(f'{name}: {len(chr_)} BG tiles')
        out.append((b''.join(chr_), bytes(mp), len(chr_)))
    return out


# ---------- Stage 9: town life ----------
# Cars, the Pulse bus and pigeons load into the boss area (cell 32 on) on outdoor maps, which never have a boss.
TOWN_CELLS = {'car': 0, 'bus': 6, 'sit': 9, 'fly': 10, 'tap': 12, 'melon': 13, 'lure': 14, 'trash': 15, 'flag': 16, 'bang': 18, 'camera': 19}
TOWN_N = 20   # car colour c at 2c; bus 3 cells; fly 2 frames; flag 2 colours; then challenge tokens and the '!'


def remap4bpp(blob, m):
    """4bpp tiles with colour indices swapped by m."""
    out = bytearray(blob)
    for t in range(len(blob) // 32):
        b = blob[t * 32:t * 32 + 32]
        idx = []
        for y in range(8):
            for x in range(8):
                bit = 7 - x
                v = ((b[y * 2] >> bit) & 1) | (((b[y * 2 + 1] >> bit) & 1) << 1) | (((b[16 + y * 2] >> bit) & 1) << 2) | (((b[16 + y * 2 + 1] >> bit) & 1) << 3)
                idx.append(m.get(v, v))
        out[t * 32:t * 32 + 32] = tile4bpp(idx)
    return bytes(out)


def scale2x_rgba(im):
    """Scale2x keeping transparency (transparent pixels go through as a key colour)."""
    key = (255, 0, 254)
    rgb = Image.new('RGB', im.size, key)
    rgb.paste(im.convert('RGB'), mask=im.split()[3].point(lambda a: 255 if a > 96 else 0))
    big = scale2x(rgb)
    out = big.convert('RGBA')
    px = out.load()
    for y in range(out.size[1]):
        for x in range(out.size[0]):
            if px[x, y][:3] == key: px[x, y] = (0, 0, 0, 0)
    return out


# Stage 13c: cars and the bus at 32 px tall (Scale2x), each 16x16 cell of the old art now four. The boss area holds
# 32 cells, so a map loads one of two sheets: A, two car colours (cells 0-15); B, one car colour (0-7) and the bus
# (8-19). The pigeons, tokens, flags and '!' (town cells 9-19) sit at cells 20-30 in both.
TOWN2_OTHER = 20


def convert_town(exp, tok_pal={}):
    im0 = Image.open(os.path.join(exp, 'combat', 'town.png')).convert('RGBA')
    tok = Image.open(os.path.join(exp, 'combat', 'tokens.png')).convert('RGBA')
    im = Image.new('RGBA', (16 * TOWN_N, 16))
    im.paste(im0, (0, 0)); im.paste(tok, (16 * 12, 0))
    pal = TOWN_PAL   # palette 7 (set by convert_combat), so night and weather tint them
    first = obj_tile_of_frame(0, BOSS_FIRST_CELL)

    def put(sheet, v, cell_im, palk):
        t = obj_tile_of_frame(0, BOSS_FIRST_CELL + v)
        for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            idx = []
            for y in range(8):
                for x in range(8):
                    p_ = cell_im.getpixel((qx * 8 + x, qy * 8 + y))
                    idx.append(nearest(c15(p_), tok_pal.get(palk, pal)) + 1 if p_[3] > 96 else 0)
            sheet[t - first + qy * 16 + qx] = tile4bpp(idx)

    # stage 14: the vehicles are drawn at 32 px (tools/art/vehicles.py), not the web game's cells through Scale2x
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'art'))
    import vehicles
    vart = vehicles.sheet()
    VX = {0: 0, 2: 64, 6: 128}   # first town cell -> x in the vehicle sheet (red car, the cab, the bus)

    def vehicle(sheet, v0, cells):   # cells: town cells left to right; each becomes 4 VRAM cells (piece p: v0 + 4p + q)
        big = vart.crop((VX[cells[0]], 0, VX[cells[0]] + 32 * len(cells), 32))
        for i in range(len(cells)):
            for q, (qx, qy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                put(sheet, v0 + i * 4 + q, big.crop((i * 32 + qx * 16, qy * 16, i * 32 + qx * 16 + 16, qy * 16 + 16)), -1)

    sheets = []
    for kind in 'AB':
        sheet = [bytes(32)] * 128
        vehicle(sheet, 0, [0, 1])                      # car colour 0
        if kind == 'A': vehicle(sheet, 8, [2, 3])      # car colour 1
        else: vehicle(sheet, 8, [6, 7, 8])             # the bus
        for c in range(9, TOWN_N):
            put(sheet, TOWN2_OTHER + c - 9, im.crop((c * 16, 0, c * 16 + 16, 16)), c)
        used = obj_tile_of_frame(0, BOSS_FIRST_CELL + TOWN2_OTHER + TOWN_N - 10) - first + 18
        sheets.append(b''.join(sheet[:used]))
    vt = lambda v: 256 + obj_tile_of_frame(0, BOSS_FIRST_CELL + v)
    tiles = [vt(TOWN2_OTHER + c - 9) if c >= 9 else 0 for c in range(TOWN_N)]
    defs = [f'#define TOWN_{n.upper()} {c}' for n, c in TOWN_CELLS.items()]
    defs.append('static const u16 townTile[%d] = {%s};  /* OBJ tile of each town cell (cars: see carTile) */'
                % (TOWN_N, ', '.join(map(str, tiles))))
    defs.append('static const u16 carTile[20] = {%s};  /* stage 13c: OBJ tile of each 32 px vehicle\'s quarter (piece p, quarter q at 4p + q; car colour c at 8c, the bus at 8) */'
                % ', '.join(str(vt(v)) for v in range(20)))
    return sheets, defs


def town_tables(maps):
    """Per map: two car lanes (tile row | 0x40 going left | 0x80 bus, 0 = none) and two pigeon spots (tx, ty; 255 = none)."""
    lanes, bx, by = [], [], []
    for m in maps:
        cs = (m.get('cars') or [])[:2] if m['ow'] else []
        for i in range(2):
            c = cs[i] if i < len(cs) else None
            lanes.append(0 if not c else c['y'] | (0x40 if c['dir'] < 0 else 0) | (0x80 if c['kind'] == 'bus' else 0))
        bs = (m.get('birds') or [])[:2] if m['ow'] else []
        for i in range(2):
            b_ = bs[i] if i < len(bs) else None
            bx.append(b_[0] if b_ else 255); by.append(b_[1] if b_ else 255)
    j = lambda a: ', '.join(map(str, a))
    return [f'static const u8 carLane[MAP_COUNT * 2] = {{{j(lanes)}}};',
            f'static const u8 birdTx[MAP_COUNT * 2] = {{{j(bx)}}};',
            f'static const u8 birdTy[MAP_COUNT * 2] = {{{j(by)}}};']


# ---------- Stage 10: minigames ----------
# Each game's background is one screen on BG1 (the web game's 256x200, 12 px down); what moves is 8x8 sprites
# from a small sheet at OBJ tile 32 (the NPC area, reloaded with the map), sprite palette 1.
MINI_COLS = ['#ffffff', '#1a1423', '#c9a26b', '#f0dc98', '#d8f060', '#5a5662', '#e8ecf0', '#e07a28', '#f2c14e', '#e8ecf8']
MINI_TILES = ['ball2', 'ball3', 'ball4', 'ball5', 'bat', 'battip', 'tball', 'racket', 'rackethead', 'bball', 'needle', 'pindot', 'pinball', 'cornertl', 'cornertr', 'cornerbl', 'cornerbr']


def convert_mini_sprites():
    W, D, BAT, TIP, TB, RK, RH, OR, FL, PB = range(1, 11)   # palette indexes (MINI_COLS + 1)
    def blank(): return [[0] * 8 for _ in range(8)]
    def sq(n, c):
        t = blank()
        for y in range(n):
            for x in range(n): t[y][x] = c
        return t
    tb = blank()
    for y in range(5):
        for x in range(5): tb[y][x] = TB if 0 < x < 4 and 0 < y < 4 else D
    bb = blank()
    for y in range(7):
        for x in range(7): bb[y][x] = OR if 0 < x < 6 and 0 < y < 6 else D
    for x in range(1, 6): bb[4][x] = D
    nd = blank()
    for y in range(8):
        for x in range(3): nd[y][x] = W
    # a flipper is a row of 5x5 rounded dots; the pinball 7x7 with a highlight
    pd = blank()
    for y in range(5):
        for x in range(5):
            if not ((x in (0, 4)) and (y in (0, 4))): pd[y][x] = FL
    pb = blank()
    for y in range(7):
        for x in range(7):
            if (x - 3) ** 2 + (y - 3) ** 2 <= 10: pb[y][x] = PB
    pb[2][2] = W
    co = blank()   # a cursor corner (the album), flipped for the others
    for i in range(6): co[0][i] = FL; co[1][i] = FL; co[i][0] = FL; co[i][1] = FL
    fh = lambda t: [r[::-1] for r in t]
    tiles = [sq(2, W), sq(3, W), sq(4, W), sq(5, W), sq(2, BAT), sq(2, TIP), tb, sq(2, RK), sq(2, RH), bb, nd, pd, pb, co, fh(co), co[::-1], fh(co[::-1])]
    chr_ = b''.join(tile4bpp([v for r in t for v in r]) for t in tiles)
    pal = sprite_palette([hexc(c) for c in MINI_COLS])
    defs = [f'#define MT_{n.upper()} {32 + i}' for i, n in enumerate(MINI_TILES)]
    return chr_, pal, defs


def convert_minis(exp, out, asm, hdr, maps=()):
    loader = ['void rcqMiniUpload(u8 *chr, u16 chrSize, u8 *map, u8 *pal);', 'void rcqLoadMini(u8 k)', '{', '    switch (k)', '    {']
    screens = [(n, MINIS.index(n), f'mini_{n}.png') for n in ['bat', 'hoops', 'tennis', 'pin']] + [('title', 10, 'title.png'), ('name', 11, 'name.png')]
    for name, k, fname in screens:
        src = Image.open(os.path.join(exp, 'combat', fname)).convert('RGB')
        full = Image.new('RGB', (256, 224), (0, 0, 0)); full.paste(src, (0, 12))
        if name in ('title', 'name'):   # the sky and the river carry on past the web game's 200 rows
            for y in range(12): full.paste(src.crop((0, 0, 256, 1)), (0, y))
            for y in range(212, 224): full.paste(src.crop((0, 199, 256, 200)), (0, y))
        path = os.path.join(exp, f'mini_{name}_full.png'); full.save(path)
        chr_, tm, pal, nt, npal, _ = convert_bg(path)
        for ext, data in (('chr', chr_), ('map', tm[:2048]), ('pal', pal)):
            open(os.path.join(out, f'mini{k}.{ext}'), 'wb').write(data)
        asm += [f'.section ".mini{k}" superfree', f'mini{k}_chr:', f'.incbin "data/mini{k}.chr"', f'mini{k}_chrend:',
                f'mini{k}_map:', f'.incbin "data/mini{k}.map"', f'mini{k}_pal:', f'.incbin "data/mini{k}.pal"', '.ends', '']
        end = len(hdr) - 1 - hdr[::-1].index('#endif')
        hdr.insert(end, f'extern char mini{k}_chr, mini{k}_chrend, mini{k}_map, mini{k}_pal;  /* {name}: {nt} tiles, {npal} palettes */')
        loader.append(f'    case {k}: rcqMiniUpload(&mini{k}_chr, &mini{k}_chrend - &mini{k}_chr, &mini{k}_map, &mini{k}_pal); break;')
    loader += ['    }', '}', '']
    loader += convert_races(exp, out, asm, hdr)
    loader += convert_pinball(exp, out, asm, hdr)
    convert_album(exp, out, asm, hdr, {m['id']: i for i, m in enumerate(maps)})
    mchr, mpal, mdefs = convert_mini_sprites()
    open(os.path.join(out, 'minispr.chr'), 'wb').write(mchr)
    open(os.path.join(out, 'minispr.pal'), 'wb').write(mpal)
    asm += ['.section ".minispr" superfree', 'minispr_chr:', '.incbin "data/minispr.chr"', 'minispr_chrend:',
            'minispr_pal:', '.incbin "data/minispr.pal"', '.ends', '']
    end = len(hdr) - 1 - hdr[::-1].index('#endif')
    hdr[end:end] = ['extern char minispr_chr, minispr_chrend, minispr_pal;'] + mdefs + \
                   [f'#define MINI_{n.upper()} {i + 1}' for i, n in enumerate(MINIS)]
    return loader


def convert_pinball(exp, out, asm, hdr):
    """Lit bumpers (radius 9, 10, 7) as 16x16 cells at OBJ tile 64, sprite palette 2; the flippers' directions;
    where the machines are."""
    import math
    im = Image.open(os.path.join(exp, 'combat', 'pinlit.png')).convert('RGBA')
    cols = sorted({c15(q) for q in im.getdata() if q[3] > 96})
    sheet = [bytes(32)] * 64
    for i in range(12):
        t = obj_tile_of_frame(0, i)
        x0, y0 = (i // 4) * 32 + (i % 2) * 16, ((i % 4) // 2) * 16
        for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            sheet[t + qy * 16 + qx] = tile4bpp([cols.index(c15(q)) + 1 if q[3] > 96 else 0 for q in
                (im.getpixel((x0 + qx * 8 + x, y0 + qy * 8 + y)) for y in range(8) for x in range(8))])
    och = b''.join(sheet[:obj_tile_of_frame(0, 11) + 18])
    open(os.path.join(out, 'pinlit.chr'), 'wb').write(och)
    open(os.path.join(out, 'pinlit.pal'), 'wb').write(sprite_palette(cols))
    asm += ['.section ".pinlit" superfree', 'pinlit_chr:', '.incbin "data/pinlit.chr"', 'pinlit_chrend:', 'pinlit_pal:', '.incbin "data/pinlit.pal"', '.ends', '']
    # flipper i at f eighths up: web angle (dir > 0 ? .45 : pi - .45) - dir * f * .9, as a unit vector x 64
    ux, uy = [], []
    for d in (1, -1):
        for f in range(9):
            a = (0.45 if d > 0 else math.pi - 0.45) - d * (f / 8) * 0.9
            ux.append(round(math.cos(a) * 64)); uy.append(round(math.sin(a) * 64))
    J = lambda a: ', '.join(map(str, a))
    arc = sorted(ARCADE)
    defs = ['extern char pinlit_chr, pinlit_chrend, pinlit_pal;',
            f'static const u16 pinLitTile[12] = {{{J(64 + obj_tile_of_frame(0, i) for i in range(12))}}};  /* 3 sizes x 4 corners */',
            f'static const s8 pinUX[18] = {{{J(ux)}}};', f'static const s8 pinUY[18] = {{{J(uy)}}};  /* flipper, eighths up */',
            f'#define ARCADE_N {len(arc)}', f'static const u8 arcadeAt[{2 * max(1, len(arc))}] = {{{J([v for a in arc for v in a] or [255, 0])}}};  /* map, text */']
    end = len(hdr) - 1 - hdr[::-1].index('#endif')
    hdr[end:end] = defs
    return []


def convert_album(exp, out, asm, hdr, index_of):
    """The photo album: one screen with every landmark's thumbnail (5 across, 48x32 each from (8, 16)), plus a
    placeholder block the ROM writes over the photos you haven't taken. Captions and where each landmark stands."""
    d = json.load(open(os.path.join(exp, 'photos', 'photos.json')))
    photos = d['photos']
    im = Image.new('RGB', (256, 224), hexc_rgb('#14102a'))
    for i, ph in enumerate(photos):
        x0, y0 = 8 + (i % 5) * 48, 16 + (i // 5) * 32
        cell = Image.new('RGB', (48, 32), hexc_rgb('#080a18'))
        t = Image.open(os.path.join(exp, 'photos', f'{i}.png')).convert('RGB')
        sc = min(46 / t.width, 30 / t.height)
        t = t.resize((max(1, round(t.width * sc)), max(1, round(t.height * sc))), Image.LANCZOS)
        cell.paste(t, ((48 - t.width) // 2, (32 - t.height) // 2))
        im.paste(cell, (x0, y0))
    path = os.path.join(exp, 'album.png'); im.save(path)
    # the placeholder: a dark blue block with a question mark (web drawAlbum)
    ph = Image.new('RGB', (48, 32), hexc_rgb('#080a18'))
    from PIL import ImageDraw
    dr = ImageDraw.Draw(ph); dr.rectangle((1, 1, 46, 30), fill=hexc_rgb('#1c2660'))
    q = ['.###.', '#...#', '...#.', '..#..', '.....', '..#..']
    for y, r in enumerate(q):
        for x, c in enumerate(r):
            if c == '#': dr.rectangle((19 + x * 2, 10 + y * 2, 20 + x * 2, 11 + y * 2), fill=hexc_rgb('#3a4a98'))
    extra = [[c15(ph.getpixel((tx * 8 + x, ty * 8 + y))) for y in range(8) for x in range(8)] for ty in range(4) for tx in range(6)]
    chr_, tm, pal, nt, npal, ex = convert_bg(path, extra)
    for ext, data in (('chr', chr_), ('map', tm[:2048]), ('pal', pal)):
        open(os.path.join(out, f'album.{ext}'), 'wb').write(data)
    asm += ['.section ".album" superfree', 'album_chr:', '.incbin "data/album.chr"', 'album_chrend:',
            'album_map:', '.incbin "data/album.map"', 'album_pal:', '.incbin "data/album.pal"', '.ends', '']
    J = lambda a: ', '.join(map(str, a))
    def split(c):   # a caption on two rows of 32
        c = ascii_text(c)
        if len(c) <= 32: return '', c
        cut = c.rfind(' ', 0, 32)
        return c[:cut], c[cut + 1:]
    caps = [split(p_['cap']) for p_ in photos]
    at = [(index_of[a['map']], a['k'], min(255, a['x'] // 2), min(255, a['y'] // 2)) for a in d['at'] if a['map'] in index_of]
    defs = ['extern char album_chr, album_chrend, album_map, album_pal;',
            f'#define PHOTO_COUNT {len(photos)}',
            f'static const u16 albumBlank[24] = {{{J(ex)}}};  /* the placeholder, 6 x 4 tilemap words */',
            'static const char *const photoCap1[%d] = {%s};' % (len(photos), ', '.join('"%s"' % c[0].replace('"', "'") for c in caps)),
            'static const char *const photoCap2[%d] = {%s};' % (len(photos), ', '.join('"%s"' % c[1].replace('"', "'") for c in caps)),
            'static const char *const photoWrap[%d] = {%s};  /* for the text box: 28 a line */' % (len(photos), ', '.join('"%s"' % '\\n'.join(l for pg in wrap(ascii_text(p_['cap'])) for l in pg).replace('"', "'") for p_ in photos)),
            f'#define PHOTO_AT {len(at)}', f'static const u8 photoAt[{4 * len(at)}] = {{{J(v for a in at for v in a)}}};  /* map, photo, x/2, y/2 */']
    end = len(hdr) - 1 - hdr[::-1].index('#endif')
    hdr[end:end] = defs


def hexc_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


RACE_LEN = {'derby': 3100, 'trail': 4200, 'race': 3900}     # web startMini
RACE_STEP = {'derby': 90, 'trail': 80, 'race': 70}
RACE_KINDS = {'derby': ['hay', 'cone', 'puddle', 'hay'], 'trail': ['goose', 'jogger', 'puddle', 'goose'], 'race': ['car', 'car', 'oil', 'car']}


def convert_races(exp, out, asm, hdr):
    """Each course: a 256x512 strip on BG1 (the whole 64x64 map, so it loops as it scrolls) and its player and obstacles
    as 16x16 cells from OBJ tile 64 (up to 16 cells), sprite palettes 2-4."""
    info = json.load(open(os.path.join(exp, 'combat', 'race.json')))
    loader = ['void rcqRaceUpload(u8 *chr, u16 chrSize, u8 *map, u8 *pal, u8 *och, u16 ochSize, u8 *opl);', 'void rcqLoadRace(u8 k)', '{', '    switch (k)', '    {']
    tiles, pals_out, defs = [], [], []
    for k, name in enumerate(RACES):
        chr_, tm, pal, nt, npal, _ = convert_bg(os.path.join(exp, 'combat', f'race_{name}_bg.png'))
        im = Image.open(os.path.join(exp, 'combat', f'race_{name}_spr.png')).convert('RGBA')
        objs = ['player'] + info['obs'][name]
        cells = []   # (object, corner, 16x16 pixels)
        for o in range(len(objs)):
            for c in range(4):
                x0, y0 = o * 32 + (c % 2) * 16, (c // 2) * 16
                px_ = [im.getpixel((x0 + x, y0 + y)) for y in range(16) for x in range(16)]
                if any(q[3] > 96 for q in px_): cells.append((o, c, px_))
        if len(cells) > 16: raise SystemExit(f'{name}: {len(cells)} sprite cells')
        sets = [frozenset(c15(q) for q in px_ if q[3] > 96) for o in range(len(objs))
                for px_ in [[q for (oo, cc, pp) in cells if oo == o for q in pp]]]
        pals, which = pack_sprite_palettes(sets, 3)
        sheet = [bytes(32)] * 64
        tile_of = [[0] * 4 for _ in objs]
        for i, (o, c, px_) in enumerate(cells):
            t = obj_tile_of_frame(0, i)
            pl = pals[which[o]]
            for qx, qy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                sheet[t + qy * 16 + qx] = tile4bpp([pl.index(c15(q)) + 1 if q[3] > 96 else 0
                    for q in (px_[(qy * 8 + y) * 16 + qx * 8 + x] for y in range(8) for x in range(8))])
            tile_of[o][c] = 64 + t
        used = max(obj_tile_of_frame(0, i) for i in range(len(cells))) + 18
        och = b''.join(sheet[:used])
        opl = b''.join(sprite_palette(p) for p in pals) + bytes(32 * (3 - len(pals)))
        for ext, data in (('chr', chr_), ('map', tm), ('pal', pal), ('och', och), ('opl', opl)):
            open(os.path.join(out, f'race{k}.{ext}'), 'wb').write(data)
        asm += [f'.section ".race{k}" superfree', f'race{k}_chr:', f'.incbin "data/race{k}.chr"', f'race{k}_chrend:',
                f'race{k}_map:', f'.incbin "data/race{k}.map"', f'race{k}_pal:', f'.incbin "data/race{k}.pal"',
                f'race{k}_och:', f'.incbin "data/race{k}.och"', f'race{k}_ochend:', f'race{k}_opl:', f'.incbin "data/race{k}.opl"', '.ends', '']
        end = len(hdr) - 1 - hdr[::-1].index('#endif')
        hdr.insert(end, f'extern char race{k}_chr, race{k}_chrend, race{k}_map, race{k}_pal, race{k}_och, race{k}_ochend, race{k}_opl;  /* {name}: {nt} tiles */')
        loader.append(f'    case {k}: rcqRaceUpload(&race{k}_chr, &race{k}_chrend - &race{k}_chr, &race{k}_map, &race{k}_pal, &race{k}_och, &race{k}_ochend - &race{k}_och, &race{k}_opl); break;')
        tiles.append(tile_of + [[0] * 4] * (4 - len(objs)))
        pals_out.append([2 + which[o] for o in range(len(objs))] + [2] * (4 - len(objs)))
    loader += ['    }', '}', '']
    J = lambda a: ', '.join(map(str, a))
    ri = info['info']
    kinds = [[(info['obs'][n].index(kk) + 1) | (0x40 if kk in ('puddle', 'oil') else 0) | (0x80 if kk == 'car' else 0) for kk in RACE_KINDS[n]] for n in RACES]
    defs += [f'static const u16 raceTile[{len(RACES) * 16}] = {{{J(t for r in tiles for o in r for t in o)}}};  /* course, object (0 player), corner */',
             f'static const u8 racePal[{len(RACES) * 4}] = {{{J(p for r in pals_out for p in r)}}};',
             f'static const u16 raceLen[{len(RACES)}] = {{{J(RACE_LEN[n] for n in RACES)}}};',
             f'static const u8 raceStep[{len(RACES)}] = {{{J(RACE_STEP[n] for n in RACES)}}};',
             f'static const u16 raceGold[{len(RACES)}] = {{{J(round(r["gold"] * 60) for r in ri)}}};  /* frames */',
             f'static const u16 raceSilver[{len(RACES)}] = {{{J(round(r["silver"] * 60) for r in ri)}}};',
             f'static const u8 raceKinds[{len(RACES) * 4}] = {{{J(v for r in kinds for v in r)}}};  /* object | 0x40 slows you | 0x80 drives */',
             'static const char *const raceWho[%d] = {%s};' % (len(RACES), ', '.join('"%s"' % r['who'] for r in ri)),
             'static const char *const raceLabel[%d] = {%s};' % (len(RACES), ', '.join('"%s"' % r['label'] for r in ri)),
             'static const char *const raceName[%d] = {%s};' % (len(RACES), ', '.join('"%s"' % r['name'] for r in ri))]
    end = len(hdr) - 1 - hdr[::-1].index('#endif')
    hdr[end:end] = defs
    return loader


# ---------- Stage 4: shops ----------
SHOP_NAME, SHOP_LOCK, SHOP_HEAD, SHOP_ITEM = 21, 9, 26, 36
ONCE, REPEAT, LOCKED, NEEDS, SEASON = 0, 1, 2, 3, 4
EFFECT_NONE, EFFECT_HEART, EFFECT_BALLS, EFFECT_KEGS, EFFECT_GINGER, EFFECT_SATCHEL = 0, 1, 2, 3, 4, 5


def convert_shops(extra):
    """Fixed records the ROM can index: header (title[24], count, pad), then items
    (name[21], lock[9], price, kind, requires, effect, message offset u16). Messages follow."""
    blob, msgs, offsets = bytearray(), bytearray(), {}
    order = ['shop', 'market']
    recs = []
    for key in order:
        sh = extra['shops'][key]
        offsets[key] = len(blob)
        head = ascii_text(tr(sh['title']))[:23].encode('latin-1').ljust(24, b'\0') + bytes((len(sh['items']), 0))
        blob += head
        names = [it['name'] for it in sh['items']]
        for it in sh['items']:
            why = it['whyAtStart']
            kind, req, lock = ONCE, 255, ''
            if it['name'] in ('Virginia Ham', 'Bag of Flour', 'Bag of Sugar', 'Landmark Card Pack'):
                kind = REPEAT
            needs = {'10 Baseballs': (7, EFFECT_BALLS), '4 Powder Kegs': (2, EFFECT_KEGS), 'Ginger Beer': (10, EFFECT_GINGER)}
            if it['name'] in needs:
                kind, req, lock = NEEDS, needs[it['name']][0], why    # lock text until you have the item
            if it['name'] in ('Cupcake', 'Rainbow Cookie'):
                kind, req, lock = REPEAT, names.index('Picnic Basket'), '???'
            elif it['name'] == 'Hanover Tomato':
                kind, lock = SEASON, 'SUMMER'      # stage 15d: June to August on the ROM's calendar
            elif why and kind != NEEDS:
                kind, lock = LOCKED, why           # needs something from a later stage
            msg = it['msg']
            if it['name'] == 'Heart Charm': msg = 'A heart charm! Your hearts grew by one.'
            if it['name'] == 'Landmark Card Pack': msg = 'You got a landmark card!'
            effect = {'Heart Charm': EFFECT_HEART, 'Big Satchel': EFFECT_SATCHEL, 'Fishing Rod': 6, 'Landmark Card Pack': 7, 'Camera': 8,
                      # stage 15c: the picnic basket and what goes in it, and what you cook with
                      'Picnic Basket': 10, 'Cupcake': 11, 'Virginia Ham': 12, 'Bag of Flour': 13, 'Bag of Sugar': 14, 'Rainbow Cookie': 15, 'Hanover Tomato': 16}.get(it['name'], EFFECT_NONE)
            if kind == NEEDS: effect = needs[it['name']][1]
            if not msg: msg = {EFFECT_BALLS: 'Ten baseballs.', EFFECT_KEGS: 'Four powder kegs.', EFFECT_GINGER: 'Your bottle is full of ginger beer.',
                               EFFECT_SATCHEL: 'A big satchel. You can carry more baseballs and kegs now.'}.get(effect, '')
            msg = msg.split(' You have ')[0] or 'Thank you!'
            mo = len(msgs)
            msgs += encode_text(it['name'], [msg])
            blob += (ascii_text(tr(it['name']))[:SHOP_NAME - 1].encode('latin-1').ljust(SHOP_NAME, b'\0') +
                     ascii_text(tr(lock) if lock != 'SUMMER' or LANG != 'es' else 'VERANO')[:SHOP_LOCK - 1].encode('latin-1').ljust(SHOP_LOCK, b'\0') +
                     bytes((min(255, it['price']), kind, req, effect, mo & 0xFF, mo >> 8)))
    defs = [f'#define SHOP_HEAD {SHOP_HEAD}', f'#define SHOP_ITEM {SHOP_ITEM}', f'#define SHOP_NAME {SHOP_NAME}',
            f'#define SHOP_LOCK {SHOP_LOCK}', '#define SHOP_ONCE 0', '#define SHOP_REPEAT 1', '#define SHOP_LOCKED 2', '#define SHOP_NEEDS 3', '#define SHOP_SEASON 4',
            '#define EFFECT_HEART 1', '#define EFFECT_BALLS 2', '#define EFFECT_KEGS 3', '#define EFFECT_GINGER 4', '#define EFFECT_SATCHEL 5', '#define EFFECT_ROD 6', '#define EFFECT_CARD 7', '#define EFFECT_CAMERA 8', f'#define SHOP_OFS_SHOP {offsets["shop"]}', f'#define SHOP_OFS_MARKET {offsets["market"]}',
            f'#define SHOP_MSGS {len(blob)}', '#define MAX_SHOP_ITEMS 16']
    return bytes(blob + msgs), defs


DOOR_OPEN, DOOR_KEYSTONES, DOOR_CARKEY, DOOR_LATER = 0, 1, 2, 3
CELL_OPEN, CELL_SOLID, CELL_DOOR, CELL_EXIT, CELL_COUNTER, CELL_BUSH, CELL_POST, CELL_LOW, CELL_LOCK, CELL_BRAZIER, CELL_RIVER, CELL_SPROUT, CELL_WATER = 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12


def main():
    global LANG
    exp, root = sys.argv[1], sys.argv[2]
    out = os.path.join(root, 'data')
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(root, 'src'), exist_ok=True)
    allmaps = json.load(open(os.path.join(exp, 'maps.json')))
    maps = sorted([m for m in allmaps if m['ow']], key=lambda m: (m['ay'], m['ax']))
    maps += sorted([m for m in allmaps if m['port'] and not m['ow']], key=lambda m: m['id'])
    solid = json.load(open(os.path.join(exp, 'solid.json')))['solid']
    pos = {(m['ax'], m['ay']): i for i, m in enumerate(maps) if m['ow']}
    index_of = {m['id']: i for i, m in enumerate(maps)}
    extra = json.load(open(os.path.join(exp, 'extra.json')))
    load_es(exp)
    chest_gid = {}
    dungeon_areas = sorted({m['area'] for m in maps if not m['ow'] and sum(1 for q in maps if q['area'] == m['area']) > 1})
    area_id = {a: i + 1 for i, a in enumerate(dungeon_areas)}   # 0 = not a dungeon
    link_flag = {}
    pickup_gid = {}
    map_anim = {}   # stage 12: map -> (first animated tile, count, frames)
    items_list = GIFT_ITEMS

    asm = ['.include "hdr.asm"', '']
    hdr = ['/* Generated by tools/snesconv.py. Do not edit. */', '#ifndef MAPS_H', '#define MAPS_H', '',
           f'#define MAP_COUNT {len(maps)}', '#define COL_STRIDE 32', '']
    nb = {k: [] for k in 'NSEW'}
    report = []
    world = json.load(open(os.path.join(exp, 'world.json')))
    combat = json.load(open(os.path.join(exp, 'combat', 'combat.json')))
    lore_refs_all = []
    for i, m in enumerate(maps):
        # Tiles the ROM swaps in at runtime, cut from the alternate renders (see export.js):
        # chests closed and open, bushes cut, locked doors / gates / cracked walls open, boss stairs.
        chests = m.get('chests') or []
        bushes = (m.get('bushes') or [])[:64]
        dyn = m.get('dyn') or []
        stairs = [(7, 8), (8, 8)] if m.get('bossT') else []
        braz = m.get('braz') or []
        swaps = []   # (image key, cx, cy)
        for q in chests: swaps.append(('alt', q['tx'], q['ty']))
        for q in chests: swaps.append(('open', q['tx'], q['ty']))
        for b in bushes: swaps.append(('alt', b[0], b[1]))
        for d in dyn:
            for c in d['cells']: swaps.append(('alt', c[0], c[1]))
        for c in stairs: swaps.append(('alt', c[0], c[1]))
        for c in braz: swaps.append(('alt', c[0], c[1]))
        # stage 15c: the row house's furniture, cells where the open render (everything bought) differs
        furn_swaps = []
        if m['id'] == 'rowhouse:0,0' and m.get('openFile'):
            b_ = Image.open(os.path.join(exp, m['file'])).convert('RGB'); o_ = Image.open(os.path.join(exp, m['openFile'])).convert('RGB')
            for item, (x0, y0, x1, y1) in enumerate(FURN_BOX):
                for cy in range(y0, y1 + 1):
                    for cx in range(x0, x1 + 1):
                        box = (cx * 32, cy * 32, cx * 32 + 32, cy * 32 + 32)
                        if b_.crop(box).tobytes() != o_.crop(box).tobytes():
                            furn_swaps.append((item, cx, cy, len(swaps))); swaps.append(('open', cx, cy))
        # Stage 13: the map at double size as metatiles; each swap is a cell's other metatile (8 bytes kept per
        # swap in the records below, so their layout stays: the metatile number, then six zeros)
        mfile = os.path.join(exp, m['file'])
        global MAX_PALS
        MAX_PALS = 7 if m.get('bossT') in BOSSES else 8   # (stage 13e: a boss room leaves palette 7 to its boss on BG2)
        mp = convert_map2x(mfile, m['w'], m['h'], swaps,
                           alt=os.path.join(exp, m['altFile']) if swaps else None,
                           opened=os.path.join(exp, m['openFile']) if swaps else None,
                           frames=[mfile[:-4] + f'.f{k}.png' for k in (1, 2, 3)])
        def words(k):
            v = mp['swap_meta'][k]
            return bytes((v & 0xFF, v >> 8)) + bytes(6)
        chr_, pal, nt = mp['tiles'], mp['pal'], mp['ntiles']
        for item, cx, cy, k in furn_swaps:
            FURN_PATCH.extend([item, cx, cy] + list(words(k)))
        if m['id'] == 'rowhouse:0,0': FURN_MAP.append(i)
        tm = mp['meta']
        anim = mp['anim']
        def cell(ch):
            return CELL_BRAZIER if ch in 'jJ' else CELL_BUSH if ch == 'b' else CELL_COUNTER if ch == 'V' else CELL_POST if ch == '+' else \
                CELL_LOCK if ch == 'L' else CELL_SPROUT if ch == 'z' else CELL_RIVER if ch == '~' else CELL_WATER if ch == 'w' and ch in solid else CELL_LOW if ch == '_' and ch in solid else CELL_SOLID if ch in solid else CELL_DOOR if ch == 'D' else CELL_EXIT if ch == 'E' else CELL_OPEN
        col = bytearray(32 * 22)
        for y, row in enumerate(m['grid']):
            for x, ch in enumerate(row):
                col[y * 32 + x] = cell(ch)
        col = bytes(col)
        chest_texts = [('Treasure', extra['gives'].get(q['item']) or ['You found something!']) for q in chests]
        world[m['id']]['_map'] = i
        wld, npcs, chest_txt, lrefs = build_world(world[m['id']], chest_texts)
        LANG = 'es'; wle = build_world(world[m['id']], chest_texts)[0]; LANG = 'en'
        open(os.path.join(out, f'm{i}.wle'), 'wb').write(wle)
        lore_refs_all += [(i, t, l) for t, l in lrefs]
        # Enemies the ROM knows; bosses are handled by the room's boss type.
        ens = [e for e in combat['enemies'][m['id']] if e[0] in ENEMY_TYPES]
        ene = bytes([len(ens)]) + b''.join(bytes((ENEMY_TYPES.index(t), tx, ty)) for t, tx, ty in ens)
        # Doors, then chests (see maps.h XTR_*).
        xtr = bytearray((m['w'], m['h'], len(m['doors'])))
        for d in m['doors']:
            tgt = index_of.get(d['to'], 255)
            need = DOOR_KEYSTONES if d['need'] == 'keystones' else DOOR_CARKEY if d['need'] == 'carkey' else DOOR_OPEN
            if tgt == 255: need = DOOR_LATER if need == DOOR_OPEN else need
            xtr += bytes((d['tx'], d['ty'], tgt, need))
        # Chests: tx, ty, id, effect, amount, text, appears-when-solved, 4 words closed, 4 words open.
        xtr.append(len(chests))
        nC = len(chests)
        for k, q in enumerate(chests):
            gid = chest_gid.setdefault(m['id'] + ':' + str(q['tx']) + ',' + str(q['ty']), len(chest_gid))
            item = q['item']
            if item.startswith('coins'): effect, amount = 0, int(item[5:])
            elif item == 'hc': effect, amount = 1, 2
            elif item == 'key': effect, amount = 3, 1
            elif item in items_list: effect, amount = 4, items_list.index(item) + 1
            elif item == 'piece': effect, amount = 5, 1
            else: effect, amount = 2, 0
            xtr += bytes((q['tx'], q['ty'], gid, effect, amount, chest_txt[k], 1 if q.get('appear') else 0))
            xtr += words(k) + words(nC + k)
        # Bushes: tx, ty and the four tilemap words of cut ground.
        xtr.append(len(bushes))
        base = 2 * nC
        for k, (bx, by) in enumerate(bushes):
            xtr += bytes((bx, by)) + words(base + k)
        base += len(bushes)
        # Room: area, solve (0 none, 1 clear), boss type (0 none, 1 foreman), entry room?
        solve = {'clear': 1, 'lit': 2, 'switch': 3}.get(m.get('solve'), 0)   # SOLVE_*
        boss = BOSSES.index(m['bossT']) + 1 if m.get('bossT') in BOSSES else 0
        reward = ['granite', 'iron', 'brick', 'bronze'].index(m['reward']) + 1 if m.get('reward') else 0
        xtr += bytes((area_id.get(m['area'], 0), solve, boss, (1 if m.get('entry') else 0) | (reward << 4)))
        # Dynamic cell groups: type (1 lock, 2 cracked wall, 3 gate), flag id or solved room, cells (tx, ty, 4 words).
        xtr.append(len(dyn))
        for d in dyn:
            kind = {'L': 1, '%': 2, 'H': 3, 'z': 4, '_': 5}.get(d['closed'], 0)   # 4 sprout, 5 its vine bridge
            if kind == 3: ref = index_of[d['solved']]
            else: ref = link_flag.setdefault(d['flag'], len(link_flag))
            xtr += bytes((kind, ref, len(d['cells']), CELL_DOOR if d['open'] == 'D' else CELL_OPEN))   # a grown sprout is the foot of its vine: you climb across
            for c in d['cells']:
                xtr += bytes((c[0], c[1])) + words(base)
                base += 1
        # Boss stairs.
        xtr.append(len(stairs))
        for c in stairs:
            xtr += bytes(c) + words(base)
            base += 1
        # Braziers: tx, ty and the four tilemap words of a lit brazier.
        xtr.append(len(braz))
        for c in braz:
            xtr += bytes(c) + words(base)
            base += 1
        # Pickups lying in the room (the key on the Enchanted Garden island): x, y (2 bytes each), kind, id.
        pk = m.get('pickups') or []
        xtr.append(len(pk))
        for it in pk:
            gid = pickup_gid.setdefault(m['id'] + ':' + it['id'], len(pickup_gid))
            kind = {'skey': 9, 'carkey': 10, 'piece': 11, 'bib': 12, 'part': 14}[it['kind']]
            xtr += bytes((it['x'] & 0xFF, it['x'] >> 8, it['y'] & 0xFF, it['y'] >> 8, kind, gid))
        # Push blocks and the switches they go on (tx, ty each).
        bl, sw = (m.get('blocks') or [])[:4], m.get('switches') or []
        xtr.append(len(bl))
        for c in bl: xtr += bytes(c)
        xtr.append(len(sw))
        for c in sw: xtr += bytes(c)
        ochr, opal = convert_npcs(exp, npcs)
        for ext, data in (('chr', chr_), ('map', tm), ('pal', pal), ('col', col), ('wld', wld), ('och', ochr), ('opl', opal), ('ene', ene), ('xtr', xtr)):
            open(os.path.join(out, f'm{i}.{ext}'), 'wb').write(data)
        size = sum(map(len, (chr_, tm, mp['grid'], pal, col, wld, ochr, opal, ene, xtr)))
        # a map's tiles fill up to a whole bank by themselves (1,024 tiles is exactly 32 KB): they get their own
        # section, so the linker can put them in a different bank from the rest of the map
        if size - len(chr_) > 0x8000: raise SystemExit(f'{m["id"]}: {size - len(chr_)} bytes of map data, over one 32 KB bank')
        # the tile set in two 32 KB chunks (1,024 tiles each), each a section of its own
        c0, c1 = chr_[:0x8000], chr_[0x8000:] or bytes(32)
        open(os.path.join(out, f'm{i}.grd'), 'wb').write(mp['grid'])
        open(os.path.join(out, f'm{i}.chr'), 'wb').write(c0)
        open(os.path.join(out, f'm{i}.ch1'), 'wb').write(c1)
        asm += [f'.section ".map{i}c" superfree', f'm{i}_chr:', f'.incbin "data/m{i}.chr"', '.ends', '',
                f'.section ".map{i}d" superfree', f'm{i}_ch1:', f'.incbin "data/m{i}.ch1"', '.ends', '',
                f'.section ".map{i}" superfree',
                f'm{i}_map:', f'.incbin "data/m{i}.map"',
                f'm{i}_grid:', f'.incbin "data/m{i}.grd"',
                f'm{i}_pal:', f'.incbin "data/m{i}.pal"',
                f'm{i}_col:', f'.incbin "data/m{i}.col"',
                f'm{i}_wld:', f'.incbin "data/m{i}.wld"',
                f'm{i}_och:', f'.incbin "data/m{i}.och"',
                f'm{i}_opl:', f'.incbin "data/m{i}.opl"',
                f'm{i}_ene:', f'.incbin "data/m{i}.ene"',
                f'm{i}_xtr:', f'.incbin "data/m{i}.xtr"', '.ends', '',
                f'.section ".map{i}e" superfree', f'm{i}_wle:', f'.incbin "data/m{i}.wle"', '.ends', '']
        hdr.append(f'extern char m{i}_chr, m{i}_ch1, m{i}_map, m{i}_grid, m{i}_pal, m{i}_col, m{i}_wld, m{i}_och, m{i}_opl, m{i}_ene, m{i}_xtr, m{i}_wle;  /* {m["name"]}: {nt} tiles, {mp["nmeta"]} metatiles */')
        if anim:
            open(os.path.join(out, f'm{i}.ani'), 'wb').write(anim[2])
            asm += [f'.section ".map{i}a" superfree', f'm{i}_ani:', f'.incbin "data/m{i}.ani"', '.db 0', '.ends', '']
            hdr.append(f'extern char m{i}_ani;  /* {anim[1]} animated tiles from tile id {anim[0]} */')
        map_anim[i] = anim
        ax, ay = m['ax'], m['ay']
        for k, (dx, dy) in zip('NSEW', ((0, -1), (0, 1), (1, 0), (-1, 0))):
            if m['ow']: nb[k].append(pos.get((ax + dx, ay + dy), 255))
            elif m['area'] in area_id: nb[k].append(index_of.get(f"{m['area']}:{ax + dx},{ay + dy}", 255))
            else: nb[k].append(255)
        report.append(f'{i:2} {m["id"]:14} {m["name"]:32} tiles {nt:4}  metatiles {mp["nmeta"]:4}  npcs {len(npcs)}  bytes {size}')

    hero_chr, hero_pal, hero_frames = convert_hero32(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'art', 'hero32.png'))
    open(os.path.join(out, 'hero.chr'), 'wb').write(hero_chr)
    open(os.path.join(out, 'hero.pal'), 'wb').write(hero_pal)
    asm += ['.section ".hero" superfree', 'hero_chr:', '.incbin "data/hero.chr"', 'hero_chrend:',
            'hero_pal:', '.incbin "data/hero.pal"', 'hero_palend:', '.ends', '']
    boss_json = json.load(open(os.path.join(exp, 'combat', 'boss.json')))
    boss_text = dict(boss_json['text'], keynames=boss_json['keynames'])
    cards = boss_json['cards']; card_ids = [c['id'] for c in cards]
    for b, cid in boss_json['bosscard'].items():   # web: a boss's last words, then its landmark card
        boss_text[b] = boss_text[b] + ['You found a landmark card: ' + cards[card_ids.index(cid)]['name'] + '!']
    # System texts, from the web game's hurt() and the swing tutorial.
    sys_texts = [('DEAD', '', ['The fog takes you...', 'You wake by the fountain in Capitol Square.']),
                 # door bounces, from the web game
                 ('KEYSTONES', '', ['The tunnel mouth is sealed. Four hollows in the stone wait for keystones.']),
                 ('CARKEY', '', ['The Carillon door is locked. The caretaker nearby might know where the key went.']),
                 ('LATER', '', ["The way in is dark. This part of Richmond isn't open yet in the SNES version."]),
                 ('NOCOINS', '', ["You don't have enough coins."]),
                 ('SOLDOUT', '', ['Sold out.']),
                 ('NOTYET', '', ["You can't buy that yet."]),
                 ('LOCKED', '', ['Locked tight. A small key from somewhere in here would open it.']),
                 ('PLATE', '', ['The chest plate rips loose!']),
                 ('DEADIN', '', ['The fog takes you...', 'You come to at the entrance.']),
                 ('CONTAINER', '', ['A heart charm! Your hearts grew by one.']),
                 ('FOREMAN_IN', 'Furnace Hall', boss_text['foremanIntro']),
                 ('FOREMAN_OUT', 'Furnace Hall', boss_text['foreman']),
                 ('TURTLE_IN', 'Quarry Pond', boss_text['turtleIntro']),
                 ('TURTLE_OUT', 'Quarry Pond', boss_text['turtle']),
                 ('WRAITH_IN', 'Heart of the Pyramid', boss_text['wraithIntro']),
                 ('WRAITH_OUT', 'Heart of the Pyramid', boss_text['wraith']),
                 ('RAVEN_IN', "The Raven's Roost", boss_text['ravenIntro']),
                 ('RAVEN_OUT', "The Raven's Roost", boss_text['raven']),
                 ('SKEY', '', ['The Gold-Bug brought back a small key!']),
                 ('BELL_IN', 'The Great Bell', boss_text['bellIntro']),
                 ('BELL_OUT', 'The Great Bell', boss_text['bell']),
                 ('VAMPIRE_IN', 'Engine 231', boss_text['vampireIntro']),
                 ('VAMPIRE_OUT', 'Engine 231', [t.replace('Rory', '@@@@@@@@') for t in boss_text['vampire']]),   # the story is named for you
                 ('SWARM', '', ['It bursts into a swarm of bats!']),
                 ('DESPERATE', '', ['Engine 231 groans. The thing is desperate!']),
                 ('ARUM_IN', 'Under the Dome', boss_text['arumIntro']),
                 ('ARUM_OUT', 'Under the Dome', boss_text['arum']),
                 ('GROW', '', [boss_text['can']]),
                 ('BLOOM', '', [boss_text['bloom']]),
                 ('CARKEY_GOT', '', ['You found the Carillon Key!', 'Bring it to the Carillon in Byrd Park.']),
                 ('PIECE1', 'Treasure', ['A heart piece! (1 of 4) Find four to grow a heart.']),
                 ('PIECE2', 'Treasure', ['A heart piece! (2 of 4) Find four to grow a heart.']),
                 ('PIECE3', 'Treasure', ['A heart piece! (3 of 4) Find four to grow a heart.']),
                 ('PIECE4', 'Treasure', ['A heart piece! That makes four. Your hearts grew by one.']),
                 ('NOPOWDER', '', ['Out of blasting powder.']),
                 ('NOBALLS', '', ['Out of baseballs.']),
                 ('NOBIKE', '', ['Save the bike for outdoors.']),
                 ('DRINK', '', ['Ahh. Every heart refilled.']),
                 ('EMPTY', '', ['The bottle is empty. The brewer refills it.']),
                 ('FULL', '', ["You can't carry any more of that."]),
                 ('BIB', 'Race Bib', boss_text['bib'])]
    # "You found the Granite Keystone! (1 of 4)" for every keystone and count (web collect())
    for k, kname in enumerate(['granite', 'iron', 'brick', 'bronze']):
        for n in range(1, 5):
            sys_texts.append((f'KEY{k}_{n}', 'Keystone', [f"You found the {boss_text['keynames'][kname]} Keystone! ({n} of 4)",
                              'All four hum together. The tunnel on Church Hill is waiting.' if n >= 4 else 'Take the stairs to head back up.']))
    # "You found the bateau oar! (1 of 3)" for every part and count (web collect 'part')
    for k, part in enumerate(['oar', 'pole', 'tiller']):
        for n in range(1, 4):
            sys_texts.append((f'PART{k}_{n}', 'Bateau Part', [f'You found the bateau {part}! ({n} of 3)',
                              "That's every part! Take them to the historian at Ancarrow's Landing." if n == 3 else
                              "The river historian at Ancarrow's Landing will want it."]))
    # Neighbourhood challenges (stage 10, web people.js offer/chalWin/chalFail/runQuiz).
    chal_defs = {c['id']: c for c in boss_json['chal']}
    chal_who, chal_map = {}, {}
    for mi, m in enumerate(maps):
        for n in world[m['id']]['npcs']:
            if n.get('chal'): chal_who[n['chal']], chal_map[n['chal']] = n['who'], mi
    for k, cid in enumerate(CHAL_IDS):
        d = chal_defs[cid]
        sys_texts.append((f'CH{k}_OFFER', d['name'], [d['intro'], 'Win and you get a Richmond city pin.']))
        sys_texts.append((f'CH{k}_AGAIN', d['name'], [d['intro'], "You've already earned this pin. Go again for a few coins?"]))
        sys_texts.append((f'CH{k}_FAIL', d['name'], ["Time's up!", f"Talk to the {chal_who[cid].lower()} to try again."]))
        sys_texts.append((f'CH{k}_GO', d['name'], ['Go!']))
    for n in range(1, len(CHAL_IDS) + 1):
        L = ['You did it!', f'You earned a Richmond city pin and 25 coins. ({n} of {len(CHAL_IDS)} pins)']
        if n == len(CHAL_IDS): L.append("That's every pin in Richmond! Your kayak paddle turns gold. It hits twice as hard now.")
        sys_texts.append((f'PIN{n}', 'City Pin', L))
    sys_texts += [('PINAGAIN', 'City Pin', ['You did it!', 'Ten coins for another win.']),
                  ('NEEDBUG', '', ["You'd need something that can fly over the water and bring things back."]),
                  ('NEEDLAMP', '', ["You'll need a lantern for this one."]),
                  ('NEEDCOIN', 'Stone House Arcade', ['You need a coin.']),
                  ('CAMNONE', 'Camera', ['Nice shot! Find a landmark to fill your album.']),
                  ('QUIZFEW', 'Tour Guide', ['Find at least three stories for your journal first, from markers, statues and people. Then come back!'])]
    for n in range(3):
        sys_texts.append((f'QUIZ{n}', 'Tour Guide', [f'{n} out of 3. Brush up on your journal and try again!']))
    lore = boss_json['lore']
    for k, l in enumerate(lore):
        # in Spanish, the quiz quotes the first sentence of the story's own Spanish
        es = ESX_DICT.get(l.get('story') or '')
        if es:
            q = es.split('. ')[0].rstrip('.') + '.'
            if len(q) > 92: q = q[:89].rsplit(' ', 1)[0] + '...'
            ESX_DICT['"' + l['quote'] + '"'] = '"' + q + '"'
        sys_texts.append((f'LORE{k}', 'Tour Guide', ['Which journal story is this from?', '"' + l['quote'] + '"']))
    # stage 10, part 3: landmark cards, fishing, frogs (web systems.js awardCard, FISH, fishUpdate, frogTick)
    for k, c in enumerate(cards):
        sys_texts.append((f'CARD{k}', c['name'], [c['fact'], 'From ' + c['src'] + '.']))
        sys_texts.append((f'CARDGOT{k}', 'Landmark Card Pack', [f"You got the {c['name']} card!"]))
    sys_texts.append(('CARDNONE', 'Landmark Cards', ["Not found yet."]))
    for k, f in enumerate(boss_json['fish']):
        a = 'an ' if f['name'][0] in 'aeiouAEIOU' else 'a '
        L = [f"You caught {a}{f['name']}!", f"{f['txt']} (+{f['coins']} coins)"]
        sys_texts.append((f'FISH{k}', 'Fishing', L))
        if f['id'] == 'sturgeon': sys_texts.append(('FISHCARD', 'Fishing', L + ['You earned the Atlantic Sturgeon card!']))
    sys_texts += [('FISHEARLY', 'Fishing', ['Too early! Nothing on the hook.']), ('FISHSTOLE', 'Fishing', ['It stole the bait and swam off.']),
                  ('FISHSNAP', 'Fishing', ['Snap! The line broke.']), ('FISHAWAY', 'Fishing', ['It got away.']),
                  ('FISHREEL', 'Fishing', ['You reel in your line.']), ('FISHFACE', '', ['Face open water to cast.']),
                  ('FISHBUSY', '', ['Too much commotion to fish.'])]
    for n in range(1, 6):
        sys_texts.append((f'FROG{n}', 'Frog', ['Five frogs! Take them to the naturalist in Byrd Park.' if n == 5 else f'Caught a frog! ({n}/5)']))
    # the opening (web PANELS): four pages; \x01 is the hero's name, filled in by the ROM
    intro = json.load(open(os.path.join(exp, 'combat', 'intro.json')))
    sys_texts.append(('INTRO', '', [p_.replace('\x01', '@@@@@@@@') for p_ in intro]))
    blob, defs = b'', []
    for k, part in enumerate(['oar', 'pole', 'tiller']):
        gid = [g for key, g in pickup_gid.items() if key.endswith(':' + part)]
        defs.append(f'#define PART_GID{k} {gid[0] if gid else 255}')
    sys_en, sys_es, blob_es = [], [], bytearray()
    for name, title, pages in sys_texts:
        defs.append(f'#define TXT_{name} {len(blob)}')
        sys_en.append(len(blob)); sys_es.append(len(blob_es))
        blob += encode_text(title, pages).replace(b'@@@@@@@@', b'\x01')
        LANG = 'es'; blob_es += encode_text(title, pages).replace(b'@@@@@@@@', b'\x01'); LANG = 'en'
    open(os.path.join(out, 'sys.txt'), 'wb').write(blob)
    open(os.path.join(out, 'sys_es.txt'), 'wb').write(blob_es)
    if len(blob_es) > 0x8000: raise SystemExit(f'sys_es.txt is {len(blob_es)} bytes, over one bank')
    LANG_H.extend([f'#define SYS_TEXTS {len(sys_en)}', f'#define SYS_LEN {len(blob)}',
             'static const u16 sysEn[%d] = {%s};' % (len(sys_en), ', '.join(map(str, sys_en))),
             'static const u16 sysEs[%d] = {%s};' % (len(sys_es), ', '.join(map(str, sys_es)))])
    asm += ['.section ".systextes" superfree', 'sys_es_txt:', '.incbin "data/sys_es.txt"', '.db 0', '.ends', '']
    if len(blob) > 0x8000: raise SystemExit(f'sys.txt is {len(blob)} bytes, over one bank')
    J = lambda a: ', '.join(map(str, a))
    fish = boss_json['fish']
    river = set(boss_json['river'])
    defs += [f'#define CARD_COUNT {len(cards)}',
             f'static const u16 cardTxt[{len(cards)}] = {{{J(f"TXT_CARD{k}" for k in range(len(cards)))}}};',
             f'static const u16 cardGotTxt[{len(cards)}] = {{{J(f"TXT_CARDGOT{k}" for k in range(len(cards)))}}};',
             'static const char *const cardName[%d] = {%s};' % (len(cards), ', '.join('"%s"' % (ascii_text(c['name']) if len(c['name']) <= 26 else ascii_text(c['name'])[:24] + '..').replace('"', "'") for c in cards)),
             f'static const u8 packCard[{len(boss_json["pack"])}] = {{{J(card_ids.index(c) for c in boss_json["pack"])}}};  /* the shop\'s card packs */',
             f'#define PACK_COUNT {len(boss_json["pack"])}',
             f'static const u8 bossCard[8] = {{{J([255] + [card_ids.index(boss_json["bosscard"][b]) if b in boss_json["bosscard"] else 255 for b in BOSSES])}}};  /* by boss type */',
             f'#define CARD_STURGEON {card_ids.index("sturgeon")}', f'#define CARD_MAYMONT {card_ids.index("maymont")}',
             f'#define FISH_COUNT {len(fish)}',
             f'static const u8 fishStr[{len(fish)}] = {{{J(round(f["str"] * 10) for f in fish)}}};  /* x10 */',
             f'static const u8 fishCoins[{len(fish)}] = {{{J(f["coins"] for f in fish)}}};',
             f'static const u16 fishTxt[{len(fish)}] = {{{J(f"TXT_FISH{k}" for k in range(len(fish)))}}};',
             f'static const u8 mapRiver[MAP_COUNT] = {{{J(1 if m["id"] in river else 0 for m in maps)}}};  /* sturgeon swim here */']
    TYPES = {'collect': 1, 'race': 2, 'defeat': 3, 'light': 4, 'tag': 5, 'quiz': 6}
    cxy, coff = [], []
    for cid in CHAL_IDS:
        d, m = chal_defs[cid], maps[chal_map[cid]]
        cells = m['lamps'] if d['type'] == 'light' else m['murals'] if d['type'] == 'tag' else m['spots']
        coff.append(len(cxy) // 2)
        for x, y in cells[:8]: cxy += [x, y]
    coff.append(len(cxy) // 2)
    tokcell = lambda ic: 255 if ic in (None, 'ball') else TOWN_CELLS[ic]
    lore_index = {l['id']: k for k, l in enumerate(lore)}
    refs = sorted({(mi, t, lore_index[l]) for mi, t, l in lore_refs_all if l in lore_index})
    title = lambda t: ascii_text(t) if len(t) <= 27 else ascii_text(t)[:25] + '..'
    defs += [f'#define CHAL_COUNT {len(CHAL_IDS)}', f'#define CHAL_QUIZ {CHAL_IDS.index("quiz")}', f'#define CHAL_LAMPS {CHAL_IDS.index("lamps")}', '#define CH_COLLECT 1', '#define CH_RACE 2', '#define CH_DEFEAT 3', '#define CH_LIGHT 4', '#define CH_TAG 5', '#define CH_QUIZ 6',
             f'/* {" ".join(f"{k + 1}={c}" for k, c in enumerate(CHAL_IDS))} (NPC byte 12) */',
             f'static const u8 chalType[{len(CHAL_IDS)}] = {{{J(TYPES[chal_defs[c]["type"]] for c in CHAL_IDS)}}};',
             f'static const u8 chalSecs[{len(CHAL_IDS)}] = {{{J(chal_defs[c]["time"] for c in CHAL_IDS)}}};',
             f'static const u8 chalFoe[{len(CHAL_IDS)}] = {{{J(ENEMY_TYPES.index(chal_defs[c]["foe"]) if chal_defs[c]["foe"] else 255 for c in CHAL_IDS)}}};',
             f'static const u8 chalN[{len(CHAL_IDS)}] = {{{J(chal_defs[c]["n"] for c in CHAL_IDS)}}};',
             f'static const u8 chalNeeds[{len(CHAL_IDS)}] = {{{J(1 if chal_defs[c]["needs"] == "bug" else 2 if chal_defs[c]["type"] == "light" else 0 for c in CHAL_IDS)}}};  /* 1 the Gold-Bug, 2 the lantern */',
             f'static const u8 chalTok[{len(CHAL_IDS)}] = {{{J(tokcell(chal_defs[c]["ic"]) for c in CHAL_IDS)}}};  /* town cell, 255 a baseball */',
             f'static const u8 chalMap[{len(CHAL_IDS)}] = {{{J(chal_map[c] for c in CHAL_IDS)}}};',
             f'static const u8 chalOff[{len(CHAL_IDS) + 1}] = {{{J(coff)}}};',
             f'static const u8 chalXY[{max(2, len(cxy))}] = {{{J(cxy or [0, 0])}}};  /* spots, lamps or murals: tx, ty */',
             f'static const u16 chalOfferTxt[{len(CHAL_IDS)}] = {{{J(f"TXT_CH{k}_OFFER" for k in range(len(CHAL_IDS)))}}};',
             f'static const u16 chalAgainTxt[{len(CHAL_IDS)}] = {{{J(f"TXT_CH{k}_AGAIN" for k in range(len(CHAL_IDS)))}}};',
             f'static const u16 chalFailTxt[{len(CHAL_IDS)}] = {{{J(f"TXT_CH{k}_FAIL" for k in range(len(CHAL_IDS)))}}};',
             f'static const u16 chalGoTxt[{len(CHAL_IDS)}] = {{{J(f"TXT_CH{k}_GO" for k in range(len(CHAL_IDS)))}}};',
             f'static const u16 pinTxt[{len(CHAL_IDS)}] = {{{J(f"TXT_PIN{n}" for n in range(1, len(CHAL_IDS) + 1))}}};',
             f'#define LORE_COUNT {len(lore)}', f'#define LORE_REFS {len(refs)}',
             f'static const u8 loreRef[{3 * max(1, len(refs))}] = {{{J([v for r in refs for v in r] or [255, 0, 0])}}};  /* map, text, story */',
             f'static const u16 loreTxt[{len(lore)}] = {{{J(f"TXT_LORE{k}" for k in range(len(lore)))}}};',
             'static const char *const loreTitle[%d] = {%s};' % (len(lore), ', '.join('"%s"' % title(l['title']).replace('"', "'") for l in lore))]
    asm += ['.section ".systext" superfree', 'sys_txt:', '.incbin "data/sys.txt"', '.ends', '']
    defs += [f'#define MAP_ROWHOUSE {FURN_MAP[0] if FURN_MAP else 255}', f'#define FURN_PATCHES {len(FURN_PATCH) // 11}',
             f'static const u8 furnPatch[{max(11, len(FURN_PATCH))}] = {{{", ".join(map(str, FURN_PATCH or [0] * 11))}}};  /* item (0 rug, 1 fern, 2 tank, 3 piano), tx, ty, 8 bytes of tilemap words */']
    # stage 15a: the quest log, the journal and the bus map (web extras.js), text in a second bank (jour.txt)
    jt, jdefs, jblob = travel_texts(lore)
    LANG = 'es'; _, _, jblob_es = travel_texts(lore); LANG = 'en'
    jen = [int(d.split()[2]) for d in jdefs if d.startswith('#define TXJ_')]
    LANG = 'es'
    _, jdefs_es, _ = travel_texts(lore)
    LANG = 'en'
    jes = [int(d.split()[2]) for d in jdefs_es if d.startswith('#define TXJ_')]
    open(os.path.join(out, 'jour_es.txt'), 'wb').write(jblob_es)
    asm += ['.section ".jourtextes" superfree', 'jour_es_txt:', '.incbin "data/jour_es.txt"', '.db 0', '.ends', '']
    LANG_H.extend([f'#define JOUR_TEXTS {len(jen)}', f'#define JOUR_LEN {len(jblob)}',
                     'static const u16 jourEn[%d] = {%s};' % (len(jen), ', '.join(map(str, jen))),
                     'static const u16 jourEs[%d] = {%s};' % (len(jes), ', '.join(map(str, jes)))])
    open(os.path.join(out, 'jour.txt'), 'wb').write(jblob)
    if len(jblob) > 0x8000: raise SystemExit(f'jour.txt is {len(jblob)} bytes, over one bank')
    asm += ['.section ".jourtext" superfree', 'jour_txt:', '.incbin "data/jour.txt"', '.db 0', '.ends', '']
    defs += jdefs + travel_tables(maps, index_of)
    sec = secret_cells(maps, world)
    defs += [f'static const u8 owSecX[OW_COUNT] = {{{", ".join(str(c[0]) for c in sec)}}};  /* stage 15c: each neighbourhood\'s hidden stash */',
             f'static const u8 owSecY[OW_COUNT] = {{{", ".join(str(c[1]) for c in sec)}}};',
             f'#define SECRET_COUNT {sum(1 for c in sec if c[0] != 255)}', '#define TALK_CURATOR 25', '#define TALK_DOG 20',
             f'#define MAP_BROAD {index_of["ow:1,0"]}', f'#define MAP_JWARD {index_of["ow:2,0"]}', f'#define MAP_CANAL {index_of["ow:4,1"]}',
             f'#define MAP_FAN {index_of["ow:1,1"]}', f'#define MAP_SHOCKOE {index_of["ow:3,1"]}', f'#define MAP_CARYTOWN {index_of["ow:0,1"]}', f'#define MAP_BRYAN {index_of["ow:0,-1"]}',
             'static const u8 paintSpot[6] = {%s};  /* stage 15d: the curator\'s three paintings: map 0 Broad Street / 1 Jackson Ward, tx, ty... as map, tx, ty pairs below */' % ', '.join(map(str, paint_spots(maps, world, index_of))), '#define TALK_SALLY 21', '#define TALK_GATOR 22', '#define TALK_TOMATO 23', '#define TALK_FEST 24',
             '#define BOSS_MAPS ' + ', '.join(str(index_of[b]) for b in ['quarry:1,0', 'pyramid:1,1', 'poe:1,0', 'carillon:1,0', 'tredegar:0,0', 'conserv:0,0', 'tunnel:0,0']),
             f'#define MAP_JEFFERSON {index_of["jefferson:0,0"]}', f'#define MAP_BELLE {index_of["ow:2,2"]}', f'#define MAP_TEXAS {index_of["ow:-1,2"]}']
    # The ending (web startRelight and CREDITS): five neighbourhoods, then pages of credits.
    relight = boss_text['relight']
    relight_maps = [index_of[r[0]] for r in relight]
    win_door = next(d for m in maps if m['id'] == 'ow:3,0' for d in m['doors'] if d['to'].startswith('tunnel'))
    def wrap(line, w=28):
        out, cur = [], ''
        for word in line.split(' '):
            if cur and len(cur) + 1 + len(word) > w: out.append(cur); cur = word
            else: cur = (cur + ' ' + word).strip()
        return out + [cur]
    groups, g = [], []
    for line in boss_text['credits'] + ['']:
        if line: g += wrap(ascii_text(line))
        elif g: groups.append(g); g = []
    pages, pg = [], []
    for g in groups:
        while len(g) > 6:                      # a long list gets split over pages
            if pg: pages.append(pg); pg = []
            pages.append(g[:5]); g = g[5:]
        if pg and len(pg) + 1 + len(g) > 7: pages.append(pg); pg = []
        pg = pg + ([''] if pg else []) + g
    if pg: pages.append(pg)
    credit_lines = [l for p_ in pages for l in p_ + ['\f']]
    hdr += ['extern char sys_txt;', 'extern char jour_txt;'] + defs + [
            # web wantSong(): outdoors 'south' below the river (ay 3) else 'city'; the Tredegar works 'forge';
            # lit interiors 'city'; every other dungeon, cave and museum 'dungeon' (song numbers from tools/mkaudio.py)
            'static const u8 mapSong[MAP_COUNT] = {%s};' % ', '.join(str(
                (2 if m['ay'] == 3 else 1) if m['ow'] else 5 if m['area'] == 'tredegar' else
                1 if m['area'] in LIT_AREAS else 3) for m in maps),
            # Lighting (stage 8, web drawNight/drawLight): 0 outdoors (dark at night), 1 a lit interior, 2 a dark room, 3 the tunnel
            'static const u8 mapDark[MAP_COUNT] = {%s};' % ', '.join(str(
                0 if m['ow'] else 1 if m.get('lit') and m['area'] != 'conserv' else 3 if m['area'] == 'tunnel' else 2) for m in maps),
            *light_tables(maps),
            *town_tables(maps),
            '#define RELIGHT_N %d' % len(relight),
            '#define MAP_WIN %d' % index_of['ow:3,0'],
            '#define WIN_X %d' % (win_door['ret'][0] * 16 + 8), '#define WIN_Y %d' % (win_door['ret'][1] * 16 + 8),
            'static const u8 relightMap[%d] = {%s};' % (len(relight), ', '.join(map(str, relight_maps))),
            'static const char *const relightName[%d] = {%s};' % (len(relight), ', '.join('"%s"' % ascii_text(r[1]) for r in relight)),
            '#define CREDIT_LINES %d' % len(credit_lines),
            'static const char *const creditLine[%d] = {%s};  /* "\\f" ends a page */' % (len(credit_lines), ', '.join('"%s"' % l.replace('"', '\\"').replace('\f', '\\f') for l in credit_lines)),
            f'#define MAP_CAPITOL {pos[(2, 1)]}',
            'static const u16 keystoneTxt[16] = {%s};' % ', '.join(f'TXT_KEY{k}_{n}' for k in range(4) for n in range(1, 5)),
            'static const u16 bossInTxt[8] = {0, TXT_FOREMAN_IN, TXT_TURTLE_IN, TXT_WRAITH_IN, TXT_RAVEN_IN, TXT_BELL_IN, TXT_ARUM_IN, TXT_VAMPIRE_IN};',
            'static const u16 bossOutTxt[8] = {0, TXT_FOREMAN_OUT, TXT_TURTLE_OUT, TXT_WRAITH_OUT, TXT_RAVEN_OUT, TXT_BELL_OUT, TXT_ARUM_OUT, TXT_VAMPIRE_OUT};',
            'static const u16 pieceTxt[4] = {TXT_PIECE4, TXT_PIECE1, TXT_PIECE2, TXT_PIECE3};  /* by pieces % 4 */', '']
    shops, shop_defs = convert_shops(extra)
    open(os.path.join(out, 'shops.bin'), 'wb').write(shops)
    LANG = 'es'; shops_es = convert_shops(extra)[0]; LANG = 'en'
    open(os.path.join(out, 'shops_es.bin'), 'wb').write(shops_es)
    asm += ['.section ".shops" superfree', 'shops_bin:', '.incbin "data/shops.bin"', '.ends', '',
            '.section ".shopses" superfree', 'shops_es_bin:', '.incbin "data/shops_es.bin"', '.ends', '']
    hdr += ['extern char shops_bin, shops_es_bin, sys_es_txt, jour_es_txt;', 'extern u8 lang;'] + shop_defs + [f'#define CHEST_COUNT {len(chest_gid)}',
            '#define CELL_OPEN 0', '#define CELL_SOLID 1', '#define CELL_DOOR 2', '#define CELL_EXIT 3', '#define CELL_COUNTER 4', '#define CELL_BUSH 5', '#define CELL_POST 6', '#define CELL_LOW 7', '#define CELL_LOCK 8', '#define CELL_BRAZIER 9', '#define CELL_RIVER 10', '#define CELL_SPROUT 11', '#define CELL_WATER 12',
            '#define DOOR_OPEN 0', '#define DOOR_KEYSTONES 1', '#define DOOR_CARKEY 2', '#define DOOR_LATER 3', '']
    bblobs, bpals, bdefs = convert_bosses(exp)
    BOSS_BG = convert_boss_bg(exp)
    for i, (bb, bp) in enumerate(zip(bblobs, bpals)):
        bgc, bgm, bgn = BOSS_BG[i]
        open(os.path.join(out, f'bossbg{i + 1}.chr'), 'wb').write(bgc)
        open(os.path.join(out, f'bossbg{i + 1}.map'), 'wb').write(bgm)
        asm += [f'.section ".bossbg{i + 1}" superfree', f'bossbg{i + 1}_chr:', f'.incbin "data/bossbg{i + 1}.chr"',
                f'bossbg{i + 1}_map:', f'.incbin "data/bossbg{i + 1}.map"', '.ends', '']
        hdr.append(f'extern char bossbg{i + 1}_chr, bossbg{i + 1}_map;')
        hdr.append(f'#define BOSSBG{i + 1}_N {bgn}')
        open(os.path.join(out, f'boss{i + 1}.chr'), 'wb').write(bb)
        open(os.path.join(out, f'boss{i + 1}.pal'), 'wb').write(bp)
        asm += [f'.section ".boss{i + 1}" superfree', f'boss{i + 1}_chr:', f'.incbin "data/boss{i + 1}.chr"', f'boss{i + 1}_chrend:',
                f'boss{i + 1}_pal:', f'.incbin "data/boss{i + 1}.pal"', '.ends', '']
        hdr.append(f'extern char boss{i + 1}_chr, boss{i + 1}_chrend, boss{i + 1}_pal;')
    hdr += bdefs + ['#define PAL_BOSS 1', '#define PAL_ITEM 7',
            f'#define AREA_COUNT {len(dungeon_areas) + 1}', f'#define LINK_COUNT {max(1, len(link_flag))}',
            '#define ITEM_HOOK 1', '#define ITEM_POWDER 2', '#define ITEM_LANTERN 3', '#define ITEM_SHIELD 4', '#define ITEM_BUG 5', '#define ITEM_CAN 6', '#define ITEM_BALLS 7', '#define ITEM_SHOES 8', '#define ITEM_BIKE 9', '#define ITEM_BOTTLE 10', '#define ITEM_ROD 11', '#define ITEM_CAMERA 12',
            '#define EFFECT_KEY 3', '#define EFFECT_ITEM 4', '#define EFFECT_PIECE 5', f'#define PICKUP_COUNT {max(1, len(pickup_gid))}',
            '#define PAL_BLOCK 3', '']
    cobj, cpal, ctables = convert_combat(exp)
    open(os.path.join(out, 'combat.chr'), 'wb').write(cobj)
    open(os.path.join(out, 'combat.pal'), 'wb').write(cpal)
    asm += ['.section ".combat" superfree', 'combat_chr:', '.incbin "data/combat.chr"', 'combat_chrend:',
            'combat_pal:', '.incbin "data/combat.pal"', '.ends', '']
    open(os.path.join(out, 'paddle2.chr'), 'wb').write(b''.join(PADDLE2))
    asm += ['.section ".paddle2" superfree', 'paddle2_chr:', '.incbin "data/paddle2.chr"', '.ends', '']
    # stage 15b: the gold paddle (every pin won): the wood's tan and cream become palette 7's dark gold and gold
    open(os.path.join(out, 'paddle2g.chr'), 'wb').write(remap4bpp(b''.join(PADDLE2), {8: 7, 11: 10, 14: 13}))
    asm += ['.section ".paddle2g" superfree', 'paddle2g_chr:', '.incbin "data/paddle2g.chr"', '.ends', '']
    hdr += ['extern char paddle2_chr, paddle2g_chr;']
    open(os.path.join(out, 'enemy.chr'), 'wb').write(ENEMY_CHR)
    asm += ['.section ".enemy" superfree', 'enemy_chr:', '.incbin "data/enemy.chr"', 'enemy_chrend:', '.ends', '']
    import shutil
    shutil.copy(os.path.join(exp, '..', 'items.chr'), os.path.join(out, 'items.chr'))
    shutil.copy(os.path.join(exp, '..', 'block.pal'), os.path.join(out, 'block.pal'))
    # stage 13d: the push block at 32 px (Scale2x of its 16x16 item cell, tiles 328/329/344/345), rows of four tiles
    it = open(os.path.join(out, 'items.chr'), 'rb').read()
    cell = [[0] * 16 for _ in range(16)]
    for q, t in enumerate((72, 73, 88, 89)):
        ix_ = untile4bpp(it[t * 32:t * 32 + 32])
        for y in range(8):
            for x in range(8): cell[(q >> 1) * 8 + y][(q & 1) * 8 + x] = ix_[y * 8 + x]
    big = scale2x_idx(cell)
    open(os.path.join(out, 'block2.chr'), 'wb').write(b''.join(
        tile4bpp([big[ty_ * 8 + y][tx_ * 8 + x] for y in range(8) for x in range(8)]) for ty_ in range(4) for tx_ in range(4)))
    asm += ['.section ".block2" superfree', 'block2_chr:', '.incbin "data/block2.chr"', '.ends', '']
    # stage 13e: the blast at 64 px, two frames (Scale2x of item cells 288-294 and 296-302); each frame 16 cells of
    # four tiles (TL, TR, BL, BR), row by row, streamed in when it shows
    def cell_idx(t):
        rows = [[0] * 16 for _ in range(16)]
        for q, tt in enumerate((t, t + 1, t + 16, t + 17)):
            ix_ = untile4bpp(it[(tt - 256) * 32:(tt - 256) * 32 + 32])
            for y in range(8):
                for x in range(8): rows[(q >> 1) * 8 + y][(q & 1) * 8 + x] = ix_[y * 8 + x]
        return rows
    boom = b''
    for f in range(2):
        img = [[0] * 32 for _ in range(32)]
        for k in range(4):
            c = cell_idx(288 + (f * 4 + k) * 2)
            for y in range(16):
                for x in range(16): img[(k >> 1) * 16 + y][(k & 1) * 16 + x] = c[y][x]
        big = scale2x_idx(img)
        for cy in range(4):
            for cx in range(4):
                for qy in range(2):
                    for qx in range(2):
                        boom += tile4bpp([big[cy * 16 + qy * 8 + y][cx * 16 + qx * 8 + x] for y in range(8) for x in range(8)])
    open(os.path.join(out, 'boom2.chr'), 'wb').write(boom)
    asm += ['.section ".boom2" superfree', 'boom2_chr:', '.incbin "data/boom2.chr"', '.ends', '']
    hdr += ['extern char boom2_chr;']
    hdr += ['extern char block2_chr;']
    asm += ['.section ".items" superfree', 'items_chr:', '.incbin "data/items.chr"', 'items_chrend:',
            'block_pal:', '.incbin "data/block.pal"', '.ends', '']
    hdr += ['extern char items_chr, items_chrend, block_pal;']
    # A challenge token takes the colours of the person who set the challenge (their sprite palette, k + 1):
    # palette 7 has no greens or blues for a melon or a lure.
    boss_json_chal = {c['id']: c['ic'] for c in boss_json['chal']}
    tok_pal, chal_pal = {}, []
    for cid in CHAL_IDS:
        pal_no = 7
        for mi, m in enumerate(maps):
            for k, n in enumerate(world[m['id']]['npcs'][:MAX_NPCS]):
                if n.get('chal') == cid and boss_json_chal[cid] in TOWN_CELLS and boss_json_chal[cid] != 'flag':
                    im = Image.open(os.path.join(exp, n['file'])).convert('RGBA')
                    tok_pal[TOWN_CELLS[boss_json_chal[cid]]] = sorted({c15(q) for q in im.getdata() if q[3] > 0})[:15]
                    pal_no = k + 1
        chal_pal.append(pal_no)
    (town_chr, townb_chr), town_defs = convert_town(exp, tok_pal)
    town_defs.append('static const u8 chalPal[%d] = {%s};  /* the token\'s sprite palette */' % (len(chal_pal), ', '.join(map(str, chal_pal))))
    open(os.path.join(out, 'town.chr'), 'wb').write(town_chr)
    open(os.path.join(out, 'townb.chr'), 'wb').write(townb_chr)
    asm += ['.section ".town" superfree', 'town_chr:', '.incbin "data/town.chr"', 'town_chrend:', '.ends', '',
            '.section ".townb" superfree', 'townb_chr:', '.incbin "data/townb.chr"', 'townb_chrend:', '.ends', '']
    hdr += ['extern char town_chr, town_chrend, townb_chr, townb_chrend;'] + town_defs
    hdr += ['extern char combat_chr, combat_chrend, combat_pal, enemy_chr, enemy_chrend;', ''] + ctables + ['']
    font = convert_font(os.path.join(exp, 'font.png'))
    open(os.path.join(out, 'font.chr'), 'wb').write(font)
    asm += ['.section ".font" superfree', 'font_chr:', '.incbin "data/font.chr"', 'font_chrend:', '.ends', '']
    hdr += ['', 'extern char hero_chr, hero_chrend, hero_pal, hero_palend, font_chr, font_chrend;', '',
            f'#define WLD_GRID {WLD_GRID}', f'#define WLD_NNPC {WLD_NNPC}', f'#define WLD_NPCS {WLD_NPCS}',
            f'#define WLD_TOFS {WLD_TOFS}', f'#define MAX_NPCS {MAX_NPCS}', f'#define NPC_REC {NPC_REC}', f'#define BOX_COLS {BOX_COLS}',
            '#define FONT_WHITE 1  /* tile for char c is FONT_WHITE + c - 32 */', '#define FONT_GOLD (1 + 0x400)  /* the same glyphs on text palette 1 */',
            '#define FRAME_TL 97', '#define FRAME_T 98', '#define FRAME_TR 99', '#define FRAME_L 100',
            '#define FRAME_R 101', '#define FRAME_BL 102', '#define FRAME_B 103', '#define FRAME_BR 104',
            '#define FRAME_MORE 105', '#define TEXT_FILL_BGR %d  /* the fills\' resting colour, for the window gradient */' % int.from_bytes(bgr555(TEXT_FILL), 'little'), '']
    for k in 'NSEW':
        hdr.append(f'static const u8 nb{k}[MAP_COUNT] = {{{", ".join(map(str, nb[k]))}}};')
    hdr += ['', f'#define MAP_START {pos[(1, 1)]}  /* The Fan */', '', '#endif', '']

    # One loader per map so the C side never needs a table of far pointers.
    loader = ['/* Generated by tools/snesconv.py. Do not edit. */', '#include <snes.h>', '#include "maps.h"', '',
              'extern void rcqUpload(u8 *ts0, u8 *ts1, u8 *meta, u8 *grid, u8 *pal, u8 *col, u8 *wld, u8 *och, u8 *opl, u8 *ene, u8 *xtr);',
              'extern void rcqAnim(u8 *frames, u16 first, u16 count);', '',
              'void rcqLoadMap(u8 i)', '{', '    switch (i)', '    {']
    for i in range(len(maps)):
        a = map_anim.get(i)
        an = f'rcqAnim(&m{i}_ani, {a[0]}, {a[1]});' if a else 'rcqAnim(0, 0, 0);'
        loader.append(f'    case {i}: rcqUpload(&m{i}_chr, &m{i}_ch1, &m{i}_map, &m{i}_grid, &m{i}_pal, &m{i}_col, lang ? &m{i}_wle : &m{i}_wld, &m{i}_och, &m{i}_opl, &m{i}_ene, &m{i}_xtr); {an} break;')
    loader += ['    }', '}', '']
    loader += convert_minis(exp, out, asm, hdr, maps)

    # An end label is used as a 16-bit address (size = end - start). If the linker puts a section at the very
    # end of a bank, a label after its last byte is $10000 and the link fails, so every section that ends
    # in a label gets a pad byte.
    asm = '\n'.join(asm).split('\n')
    out = []
    for k, line in enumerate(asm):
        if line.strip() == '.ends' and out and out[-1].rstrip().endswith(':'):
            out.append('.db 0')
        out.append(line)
    open(os.path.join(root, 'maps.asm'), 'w').write('\n'.join(out))
    open(os.path.join(root, 'maps.h'), 'w').write('\n'.join(hdr))
    open(os.path.join(root, 'src', 'maploader.c'), 'w').write('\n'.join(loader))
    n_ui = ui_tables(root)
    open(os.path.join(root, 'src', 'lang_es.h'), 'w').write('/* Generated by tools/snesconv.py. Do not edit. */\n' + '\n'.join(LANG_H) + '\n')
    print(f'Spanish: {n_ui} UI strings')
    print('\n'.join(report))


if __name__ == '__main__':
    main()
