"""Drive the ROM in the snes9x core for tests: read game variables from WRAM by symbol,
path-find over the collision grid, steer the hero, press buttons, take screenshots.

    lab = Lab('RiverCityQuest.sfc', 'RiverCityQuest.sym', repo_root)
    lab.run(None, 120)
    lab.walk_to_cell(7, 9); lab.face('down'); lab.press('A')
"""
import os
from collections import deque
import numpy as np
import stable_retro as retro
from PIL import Image

ORDER = ['B', 'Y', 'SELECT', 'START', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'A', 'X', 'L', 'R']
DIRS = {'down': 'DOWN', 'up': 'UP', 'left': 'LEFT', 'right': 'RIGHT'}
MAP_W, MAP_H, HALF = 32, 22, 5


class Lab:
    pad2, pad2_used = '', False   # the second pad (run2)

    def __init__(self, rom, sym, root):
        self.rom = rom
        self.emu = retro.RetroEmulator(rom)
        self.data = retro.data.GameData()
        self.emu.configure_data(self.data)
        self.root = root
        self.sym = {}
        for line in open(sym):
            parts = line.split()
            if len(parts) == 2 and not parts[0].startswith('['):
                try:
                    self.sym[parts[1]] = int(parts[0], 16)
                except ValueError:
                    pass

    # ---------- memory ----------
    def ram(self, name, size=1, signed=False, index=0):
        self.data.update_ram()
        addr = self.sym[name] + index * size
        wram = self.data.memory.blocks[0x7E0000]
        off = addr - 0x7E0000
        v = int(wram[off]) | (int(wram[off + 1]) << 8 if size == 2 else 0)
        if signed and size == 2 and v >= 0x8000:
            v -= 0x10000
        return v

    @property
    def pos(self):
        return self.ram('px', 2, True), self.ram('py', 2, True)

    @property
    def map(self):
        return self.ram('curMap')

    # ---------- input ----------
    def run(self, buttons, frames):
        mask = np.zeros(12, dtype=np.uint8)
        for b in (buttons or '').split('+'):
            if b:
                mask[ORDER.index(b.upper())] = 1
        mask2 = np.zeros(12, dtype=np.uint8)
        for b in self.pad2.split('+'):
            if b:
                mask2[ORDER.index(b.upper())] = 1
        for _ in range(frames):
            self.emu.set_button_mask(mask, 0)
            if self.pad2 or self.pad2_used:
                self.emu.set_button_mask(mask2, 1)
                self.pad2_used = bool(self.pad2)
            self.emu.step()

    def run2(self, buttons, frames, p1=None):
        """Hold buttons on the second pad (and p1 on the first)."""
        self.pad2 = buttons or ''
        self.run(p1, frames)
        self.pad2 = ''
        self.run(None, 1)

    def wait_ready(self, limit=240):
        """Wait until the game takes buttons again: its loop running (a new song stops it while it loads), and the
        hero not swinging, spinning, dashing, on the hook or knocked back (START and B are ignored then)."""
        for _ in range(limit):
            f = self.ram('frameCount', 2)
            self.run(None, 2)
            if self.ram('frameCount', 2) != f and not any(self.ram(n) for n in ('atk', 'spin', 'kt', 'hookSt', 'dash')):
                return True
        return False

    def press(self, button, settle=2):
        self.run(button, 1)
        self.run(None, settle)

    def screenshot(self, path):
        Image.fromarray(self.emu.get_screen()).save(path)

    # ---------- the streamed map ----------
    def vram_wram(self):
        """Copies of VRAM and WRAM, out of a snes9x save state."""
        st = self.emu.get_state()
        o = st.index(b'VRA:065536:') + 11
        v = st[o:o + 65536]
        o = st.index(b'RAM:131072:', o + 65536) + 11
        return v, st[o:o + 131072]

    def shown_scroll(self):
        """BG1's scroll in the PPU, what's really on the screen (camX and camY are half worked out now and then when
        the emulator stops: before they're kept on the map, say)."""
        st = self.emu.get_state()
        o = st.index(b'PPU:') + 11
        return int.from_bytes(st[o + 16:o + 18], 'big'), int.from_bytes(st[o + 18:o + 20], 'big')

    def oam(self, slot):
        """(x, y) of a sprite in the PPU's own copy of OAM; y is 224 or more when it's hidden or below the screen."""
        st = self.emu.get_state()
        oam = st[self._oam_at(st):][:544]
        hi = oam[512 + slot // 4] >> (slot % 4 * 2) & 3
        return oam[slot * 4] | (hi & 1) << 8, oam[slot * 4 + 1]

    def _oam_at(self, st):
        if not hasattr(self, '_oam_ofs'):
            # snes9x keeps OAM whole in its PPU block: find it by the game's own copy, which the last VBlank sent
            self.data.update_ram()
            w = self.data.memory.blocks[0x7E0000]
            a = self.sym['oamMemory'] - 0x7E0000
            want = bytes(w[a:a + 512])
            p = st.index(b'PPU:')
            self._oam_ofs = st.index(want[:256], p) - p
        return st.index(b'PPU:') + self._oam_ofs

    def colour_errors(self, screen=None):
        """CGRAM against the game's own data: (wrong colours in the sprites' palettes 5-7, which are loaded once at
        power-on, wrong colours in the map's palettes 0-6). Palette 7 is a boss's, and 1 and 5 are the window's gradient.
        screen: a minigame's or the album's palette file instead (all eight palettes, and no window). Not the bus ride."""
        st = self.emu.get_state()
        o = st.index(b'PPU:') + 11 + 63
        cg = [int.from_bytes(st[o + 2 * k:o + 2 * k + 2], 'big') for k in range(256)]

        def pal(name):
            with open(os.path.join(self.root, 'data', name), 'rb') as f:
                p = f.read()
            return [p[k] | p[k + 1] << 8 for k in range(0, len(p), 2)]
        obj = sum(a != b for a, b in zip(cg[208:256], pal('combat.pal')))
        if screen:
            return obj, sum(a != b for a, b in zip(cg[:128], pal(screen + '.pal')))
        bg = sum(k not in (0, 1, 5) and cg[k] != c for k, c in enumerate(pal(f'm{self.map}.pal')[:112]))
        return obj, bg

    def stream_errors(self, view=False):
        """Stand still first. Check the 35x31 tiles src/stream.c has loaded: (slots whose use count is wrong, wrong
        tilemap words, tiles whose pixels in VRAM aren't the map's). All 0 when the stream is right.
        view=True: only the tiles on the screen this frame (the PPU's own scroll), moving or not; no use counts."""
        v, r = self.vram_wram()
        base = {n: self.sym[n] - 0x7E0000 for n in ('sL', 'sT', 'stTW', 'stTH', 'tsAddr', 'tsBank', 'stMetaAddr',
                'stMetaBank', 'sGrid', 'gridRow', 'ringSlot', 'sRef')}

        def w(n, i=0):
            o = base[n] + 2 * i
            return r[o] | r[o + 1] << 8
        if not hasattr(self, 'romdata'):
            self.romdata = open(self.rom, 'rb').read()
        rom = self.romdata

        def at(bank, addr):
            return (bank & 0x7F) * 0x8000 + (addr & 0x7FFF)
        ts = [at(r[base['tsBank'] + k], w('tsAddr', k)) for k in (0, 1)]
        meta = at(r[base['stMetaBank']], w('stMetaAddr'))
        uses, words, tiles = [0] * 1024, 0, 0
        rows, cols = range(w('sT'), w('sT') + 31), range(w('sL'), w('sL') + 35)
        if view:
            sx, sy = self.shown_scroll()
            rows, cols = range((sy + 1) >> 3, ((sy + 224) >> 3) + 1), range(sx >> 3, ((sx + 255) >> 3) + 1)
        for ty in rows:
            for tx in cols:
                a = (0x4000 + ((ty & 32) << 6) + ((tx & 32) << 5) + ((ty & 31) << 5) + (tx & 31)) * 2
                slot = (v[a] | v[a + 1] << 8) & 0x3FF if view else w('ringSlot', (ty & 63) << 6 | (tx & 63))
                uses[slot] += 1
                if tx >= w('stTW') or ty >= w('stTH') or not slot:
                    continue
                cell = w('sGrid', w('gridRow', ty >> 2) // 2 + (tx >> 2))
                m = meta + cell * 32 + ((ty & 3) * 4 + (tx & 3)) * 2
                mw = rom[m] | rom[m + 1] << 8
                if (v[a] | v[a + 1] << 8) != ((mw >> 1 & 0x1C00) | (mw & 0xC000) | slot):
                    words += 1
                if w('sRef', slot) < 0x4000:   # (the animated tiles change)
                    t = ts[(mw & 0x7FF) >> 10] + (mw & 0x3FF) * 32
                    tiles += v[slot * 32:slot * 32 + 32] != rom[t:t + 32]
        if view:
            return words, tiles
        refs = sum(w('sRef', k) != uses[k] for k in range(1, 1024) if not 0x4000 <= w('sRef', k) < 0x8000)
        return refs, words, tiles

    def stream_run(self, legs, bike=False):
        """Run about and look at every frame on show. Returns (frames with a wrong tile, the furthest the camera
        was behind the hero, in screen pixels, how many frames were looked at)."""
        bad, lag, n, m = 0, 0, 0, self.map
        for d, k in legs:
            for _ in range(k):
                if bike: self.poke('riding', 1)
                self.run(d, 1)
                if self.map != m or self.ram('mirrorINIDISP') != 15 or self.ram('boxState'):
                    return bad, lag, n
                n += 1
                bad += self.stream_errors(True) != (0, 0)
                x, y = self.pos
                tx = max(0, min(self.ram('mapW') * 16 - 128, x - 64))
                ty = max(0, min(self.ram('mapH') * 16 - 112, y - 56))
                sx, sy = self.shown_scroll()
                lag = max(lag, abs(sx - 2 * tx), abs(sy - 2 * ty))
        return bad, lag, n

    def stream_walk(self, legs=(('DOWN', 60), ('UP', 60), ('RIGHT', 90), ('LEFT', 90))):
        """Walk about, let the map finish loading after each leg, and return the worst stream_errors()."""
        worst = (0, 0, 0)
        for d, n in legs:
            self.run_safe(d, n)   # (not off the map)
            still = 0
            for f in range(600):   # (no enemies: a crab's hit in the last frames moved the camera, and an edge was loading when we looked)
                for k in range(6): self.poke('enAlive', 0, k)
                self.run(None, 1)
                busy = any(self.ram(n, z) for n, z in (('opK', 1), ('upN', 2), ('wrN', 2), ('kt', 1)) if n in self.sym)
                still = 0 if busy else still + 1
                if f >= 60 and still >= 8: break   # (nothing moving and nothing left to load; if it never stops, that's wrong too)
            worst = tuple(map(max, worst, self.stream_errors()))
        return worst

    def banner(self):
        """The banner on the screen: BG3's row 25, read from VRAM (the game's own copy may not have been drawn)."""
        v, s = self.vram_wram()[0], ''
        for c in range(32):
            a = (0x5800 + 25 * 32 + c) * 2
            tile = (v[a] | v[a + 1] << 8) & 0x3FF
            s += chr(tile + 31) if 1 <= tile < 96 else ' '
        return s.strip()

    # ---------- movement ----------
    def map_named(self, name):
        """Map index by its name, from the comments in the generated maps.h."""
        import re
        for line in open(os.path.join(self.root, 'maps.h')):
            m = re.match(r'extern char m(\d+)_chr.*/\* (.*?)(: \d+ tiles, \d+ metatiles)? \*/', line)
            if m and m.group(2) == name:
                return int(m.group(1))
        raise KeyError(name)

    def solid_grid(self):
        """The live collision grid (colRam), so opened doors and cut bushes count."""
        self.data.update_ram()
        wram = self.data.memory.blocks[0x7E0000]
        off = self.sym['colRam'] - 0x7E0000
        col = [int(wram[off + i]) for i in range(MAP_W * MAP_H)]
        w, h = self.ram('mapW'), self.ram('mapH')
        # doors and stairs (2, 3) count as walls for routing, so a route never wanders out of the map
        walls = {1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12} | (set() if self.ram('hasKayak') else {10})
        grid = [[1 if (x >= w or y >= h or col[y * MAP_W + x] in walls) else 0
                 for x in range(MAP_W)] for y in range(MAP_H)]
        for k in range(self.ram('blkN')):
            grid[self.ram('blkTY', 1, False, k)][self.ram('blkTX', 1, False, k)] = 1
        def mark(x0, y0, x1, y1):
            for cy in range(max(0, y0 // 16), min(MAP_H - 1, y1 // 16) + 1):
                for cx in range(max(0, x0 // 16), min(MAP_W - 1, x1 // 16) + 1):
                    grid[cy][cx] = 1
        # townspeople (some wander, so take every cell they touch)
        for k in range(self.ram('npcCount')):
            nx, ny = self.ram('npcX', 2, True, k), self.ram('npcY', 2, True, k)
            mark(nx - 6, ny - 6, nx + 6, ny + 6)
        # cars and the bus, with room to spare: they stop for you, so walking into one never ends
        for k in range(2):
            if 'carOn' in self.sym and self.ram('carOn', 1, False, k):
                cx, cy = self.ram('carX', 2, True, k) >> 4, self.ram('carY', 2, True, k)
                half = 20 if self.ram('carBus', 1, False, k) else 13
                mark(cx - half - 6, cy - 4, cx + half + 6, cy + 4)
        return grid

    def path(self, goal):
        grid = self.solid_grid()
        grid[goal[1]][goal[0]] = 0
        x, y = self.pos
        start = (x // 16, y // 16)
        prev, q = {start: None}, deque([start])
        while q:
            c = q.popleft()
            if c == goal:
                break
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + dx, c[1] + dy)
                if 0 <= n[0] < MAP_W and 0 <= n[1] < MAP_H and n not in prev and not grid[n[1]][n[0]]:
                    prev[n] = c
                    q.append(n)
        if goal not in prev:
            raise RuntimeError(f'no path from {start} to {goal}')
        out, c = [], goal
        while c:
            out.append(c)
            c = prev[c]
        return out[::-1]

    def steer_to(self, tx, ty, limit=400):
        """Walk to pixel (tx, ty), one axis at a time, using the live position."""
        prefer_x = True
        for _ in range(limit):
            x, y = self.pos
            if abs(x - tx) <= 1 and abs(y - ty) <= 1:
                return True
            moves = []
            if abs(x - tx) > 1: moves.append('RIGHT' if tx > x else 'LEFT')
            if abs(y - ty) > 1: moves.append('DOWN' if ty > y else 'UP')
            if not prefer_x: moves.reverse()
            self.run(moves[0], 1)
            if self.pos == (x, y):          # that axis is blocked: try the other one next time
                prefer_x = not prefer_x
        return False

    def walk_to_cell(self, cx, cy):
        # People wander and cars drive, so a blocked step means: look again and take a new route.
        for attempt in range(8):
            ok = True
            try:
                route = self.path((cx, cy))
            except RuntimeError:
                if attempt == 7: raise
                self.run(None, 30)
                continue
            for c in route[1:]:
                if not self.steer_to(c[0] * 16 + 8, c[1] * 16 + 8, 400 if attempt == 7 else 60):
                    ok = False
                    break
            if ok:
                self.run(None, 2)
                return
            # a message that popped up on the way (a frog caught in the rain, say): read it through
            for _ in range(30):
                if self.ram('boxState') not in (1, 2, 3): break
                self.run('A', 1); self.run(None, 5)
            # a car that has stopped for us waits as long as we stand there: step back out of its way and let it go
            x, y = self.pos
            for k in range(2):
                if 'carOn' in self.sym and self.ram('carOn', 1, False, k):
                    ax, ay = self.ram('carX', 2, True, k) >> 4, self.ram('carY', 2, True, k)
                    if abs(ax - x) < 40 and abs(ay - y) < 24:
                        self.run_safe('DOWN' if y >= ay else 'UP', 16)
                        self.run(None, 90)
                        break
            # someone out for a walk, standing where we're going: give them room, and time to move on
            for k in range(self.ram('npcCount')):
                ax, ay = self.ram('npcX', 2, True, k), self.ram('npcY', 2, True, k)
                if abs(ax - x) < 20 and abs(ay - y) < 20:
                    self.run_safe('DOWN' if y >= ay else 'UP', 16)
                    self.run(None, 150)
                    break
            # something in the way: an animal close by gets the paddle, otherwise wait for traffic
            x, y = self.pos
            near = [k for k in range(self.ram('enCount')) if self.enemy(k)['alive']
                    and abs(self.enemy(k)['x'] - x) + abs(self.enemy(k)['y'] - y) < 48]
            if near:
                self.fight(near[0], 300)
            else:
                self.run(None, 20)
        npcs = [(self.ram('npcX', 2, True, k), self.ram('npcY', 2, True, k)) for k in range(self.ram('npcCount'))]
        raise RuntimeError(f'stuck near {self.pos} heading for cell {(cx, cy)} (map {self.map}, people at {npcs})')

    def face(self, d):
        """Turn without moving: tap the direction for one frame, then step back if it moved."""
        want = {'down': 0, 'up': 1, 'left': 2, 'right': 3}.get(d)
        x, y = self.pos
        for _ in range(4):   # a one-frame tap can fall in a long frame: check it took
            self.run(DIRS[d], 1)
            self.steer_to(x, y, 20)
            self.run(None, 3)      # let the step back finish before the turn (else the tap can land in its frame)
            self.run(DIRS[d], 1)
            self.run(None, 2)
            if want is None or self.ram('heroDir') == want:
                break

    # ---------- combat ----------
    def enemy(self, k):
        return {'x': self.ram('enX', 2, True, k) >> 4, 'y': self.ram('enY', 2, True, k) >> 4,
                'alive': self.ram('enAlive', 1, False, k), 'type': self.ram('enType', 1, False, k),
                'hp': self.ram('enHp', 1, False, k)}

    def power_cycle(self):
        """Switch the console off and on: a fresh emulator, keeping only the battery-backed SRAM."""
        import gc
        self.data.update_ram()
        sram = bytes(self.data.memory.blocks[0x700000])
        del self.emu
        gc.collect()
        self.emu = retro.RetroEmulator(self.rom)
        self.data = retro.data.GameData()
        self.emu.configure_data(self.data)
        for i, v in enumerate(sram):
            self.data.memory.assign(0x700000 + i, '|u1', v)

    def poke(self, name, value, index=0):
        """Write one byte of a game variable (for tests that need a set-up state)."""
        self.data.memory.assign(self.sym[name] + index, '|u1', value)

    def _exit_ahead(self, d):
        """Would a step in direction d put the hero's feet on a door or an exit?"""
        x, y = self.pos
        dx, dy = {'UP': (0, -6), 'DOWN': (0, 6), 'LEFT': (-6, 0), 'RIGHT': (6, 0)}[d]
        if (x + dx * 2 < 0 or y + dy * 2 < 0 or x + dx * 2 >= self.ram('mapW') * 16 or y + dy * 2 >= self.ram('mapH') * 16):
            return True   # keep well clear of the room's open edges
        nx, ny = x + dx, y + dy
        w, h = self.ram('mapW'), self.ram('mapH')
        if nx < 0 or ny < 0 or nx >= w * 16 or ny >= h * 16:
            return True
        if self.ram('colRam', 1, False, (y // 16) * MAP_W + x // 16) in (2, 3):
            # knocked onto the stairs already: only a step toward the middle of the room takes him off them
            cx, cy = w * 8, h * 8
            return abs(nx - cx) + abs(ny - cy) >= abs(x - cx) + abs(y - cy)
        return self.ram('colRam', 1, False, (ny // 16) * MAP_W + nx // 16) in (2, 3)

    def run_safe(self, d, frames):
        """Run in direction d unless that walks out of the room."""
        for _ in range(frames):
            if self._exit_ahead(d):
                return
            self.run(d, 1)

    def fight(self, k, limit=1500):
        """Chase enemy k and swing at it until it is gone. Returns frames used, or None.
        Never steps onto a door, an exit or off the map."""
        for f in range(limit):
            e = self.enemy(k)
            if not e['alive']:
                return f
            if getattr(self, 'heal', False) and self.ram('hp') <= 2:
                self.poke('hp', self.ram('hpMax'))   # (a play test checks the game, not our dodging)
            x, y = self.pos
            dx, dy = e['x'] - x, e['y'] - y
            if abs(dx) + abs(dy) < 20 and (abs(dx) < 8 or abs(dy) < 8):
                d = ('RIGHT' if dx > 0 else 'LEFT') if abs(dx) >= abs(dy) else ('DOWN' if dy > 0 else 'UP')
                self.run_safe(d, 1)
                self.press('A', 15)
            else:
                if abs(dx) > abs(dy) and abs(dy) > 3:
                    order = ['DOWN' if dy > 0 else 'UP', 'RIGHT' if dx > 0 else 'LEFT']
                elif abs(dx) >= 8:
                    order = ['RIGHT' if dx > 0 else 'LEFT', 'DOWN' if dy > 0 else 'UP']
                else:
                    order = ['DOWN' if dy > 0 else 'UP', 'RIGHT' if dx > 0 else 'LEFT']
                self.run_safe(order[0], 1)
                if self.pos == (x, y):
                    # blocked: sidestep a whole half-cell, whichever way is open
                    side = [order[1]] + [d for d in ('UP', 'DOWN', 'LEFT', 'RIGHT') if d != order[1] and d != order[0]]
                    for d in side:
                        before = self.pos
                        self.run_safe(d, 8)
                        if self.pos != before:
                            break
        return None


# ---------- getting around the overworld ----------

def _neighbours(root):
    import re
    h = open(os.path.join(root, 'maps.h')).read()
    return {d: [int(v) for v in re.search(r'nb%s\[MAP_COUNT\] = \{([^}]*)\}' % d, h).group(1).split(',')] for d in 'NSEW'}


def _edge_open(root, m, d):
    """Whether map m has a walkable cell on its d edge (outdoor maps are 32x22)."""
    col = open(os.path.join(root, 'data', f'm{m}.col'), 'rb').read()
    cells = [col[(0 if d == 'N' else 21) * 32 + x] for x in range(32)] if d in 'NS' else \
            [col[y * 32 + (0 if d == 'W' else 31)] for y in range(22)]
    return any(c in (0, 10) for c in cells)


def route(lab, dest):
    """The edges to take (N, S, E, W) from the current map to dest, breadth first."""
    from collections import deque
    nb = _neighbours(lab.root)
    prev, q = {lab.map: None}, deque([lab.map])
    while q:
        m = q.popleft()
        for d in 'NSEW':
            n = nb[d][m]
            if n != 255 and n not in prev and _edge_open(lab.root, m, d):
                prev[n] = (m, d)
                q.append(n)
    out, m = [], dest
    while prev[m]:
        m, d = prev[m]
        out.append(d)
    return out[::-1]


def leave(lab, d, close_box):
    """Walk off the map's d edge through the open cell nearest the middle."""
    g, w, h = lab.solid_grid(), lab.ram('mapW'), lab.ram('mapH')
    if d in 'NS':
        y = 0 if d == 'N' else h - 1
        cells, key = [(x, y) for x in range(w) if not g[y][x]], 'UP' if d == 'N' else 'DOWN'
    else:
        x = 0 if d == 'W' else w - 1
        cells, key = [(x, y) for y in range(h) if not g[y][x]], 'LEFT' if d == 'W' else 'RIGHT'
    cells.sort(key=lambda c: abs(c[0] - w // 2) + abs(c[1] - h // 2))
    m0 = lab.map
    want = _neighbours(lab.root)[d][m0]
    for c in cells:
        try:
            lab.walk_to_cell(*c)
        except RuntimeError:
            pass
        if lab.map == m0:
            lab.run(key, 30)
            lab.run(None, 40)
        close_box()
        if lab.map == want:
            return True
        if lab.map != m0:
            # stumbled through a door on the way: walk back out the way we came
            for back in ('DOWN', 'UP', 'LEFT', 'RIGHT'):
                lab.run(back, 40)
                lab.run(None, 40)
                close_box()
                if lab.map == m0:
                    break
            if lab.map != m0:
                return False
    return False


def _step_in(lab):
    """Just arrived over an edge: walk a little way in, so the next walk can't step straight back over it."""
    x, y = lab.pos
    w, h = lab.ram('mapW') * 16, lab.ram('mapH') * 16
    for d, near in (('RIGHT', x < 16), ('LEFT', x > w - 16), ('DOWN', y < 16), ('UP', y > h - 16)):
        if near:
            lab.run(d, 10)
            lab.run(None, 2)
            return


def travel(lab, dest, close_box):
    """Walk map to map to dest, planning again after every leg (a door or an edge can send you somewhere else)."""
    for leg in range(24):
        if lab.map == dest:
            _step_in(lab)
            return
        d, m0 = route(lab, dest)[0], lab.map
        for attempt in range(3):   # people and traffic move: if every way out was blocked, wait and look again
            if leave(lab, d, close_box) or lab.map != m0: break
            close_box(); lab.run(None, 90)
        else:
            lab.screenshot(os.environ.get('STUCK_PNG', '/tmp/stuck.png'))
            raise RuntimeError(f'stuck leaving map {lab.map} {d} at {lab.pos}')
        _step_in(lab)
    raise RuntimeError(f'travel ended on map {lab.map}, not {dest}')
