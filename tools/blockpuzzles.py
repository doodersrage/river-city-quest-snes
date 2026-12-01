#!/usr/bin/env python3
"""Check every push-block room by trying everything: each set of block places that can be reached (the rules are
tryPush's, src/dungeon.c), and where the hero can walk in it. It fails if
  - the room can't be solved, or
  - the hero can be shut in, with no way out to another room (from outside a room resets its blocks).
It also counts the places the puzzle can't be solved from without leaving and coming back.
The hero is taken to be in one cell at a time.
Usage: blockpuzzles.py [--sideways]   (--sideways: only left and right, as it was before stage 22b)"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = [(-1, 0), (1, 0)] + ([] if '--sideways' in sys.argv else [(0, -1), (0, 1)])
WALK = [(-1, 0), (1, 0), (0, -1), (0, 1)]
OPEN, DOOR, EXIT = 0, 2, 3
header = open(os.path.join(ROOT, 'maps.h')).read()


def table(name):
    return list(map(int, re.search(name + r'\[[^]]*\] = \{([^}]*)\}', header)[1].split(',')))


def room(n):
    """(width, height, push-block solve?, blocks, switches) from a room's data, in the order rcqUpload reads it"""
    x = open(os.path.join(ROOT, 'data', f'm{n}.xtr'), 'rb').read()
    p = 2
    p += 1 + 4 * x[p]           # doors
    p += 1 + 23 * x[p]          # chests
    p += 1 + 10 * x[p]          # bushes
    solve = x[p + 1]
    p += 4
    groups = x[p]
    p += 1
    for _ in range(groups):
        p += 4 + 10 * x[p + 2]
    p += 1 + 10 * x[p]          # stairs
    p += 1 + 10 * x[p]          # braziers
    p += 1 + 6 * x[p]           # pickups

    def cells(p):
        return [(x[p + 1 + 2 * k], x[p + 2 + 2 * k]) for k in range(x[p])], p + 1 + 2 * x[p]
    blocks, p = cells(p)
    switches, p = cells(p)
    return x[0], x[1], solve == 3, blocks, switches


def main():
    nb = {d: table(t) for d, t in (((-1, 0), 'nbW'), ((1, 0), 'nbE'), ((0, -1), 'nbN'), ((0, 1), 'nbS'))}
    bad = found = 0
    for n in range(len(nb[(1, 0)])):
        w, h, solves, blocks, switches = room(n)
        if not blocks:
            continue
        found += 1
        name = re.search(rf'extern char m{n}_chr.*?/\* (.*?)(?:: \d+ tiles.*?)? \*/', header)[1]
        col = open(os.path.join(ROOT, 'data', f'm{n}.col'), 'rb').read()

        def cell(x, y):
            return col[y * 32 + x] if 0 <= x < w and 0 <= y < h else 1

        def ways_out():
            """each place to leave by (and so to come in by): a list of its cells"""
            out = []
            for d, t in nb.items():
                if t[n] == 255:
                    continue
                edge = [(x, y) for y in range(h) for x in range(w) if cell(x, y) == OPEN and cell(x + d[0], y + d[1]) == 1
                        and not (0 <= x + d[0] < w and 0 <= y + d[1] < h)]
                if edge:
                    out.append(edge)
            stairs = [(x, y) for y in range(h) for x in range(w) if cell(x, y) in (DOOR, EXIT)]
            return out + ([stairs] if stairs else [])

        def region(start, at):
            seen, todo = {start}, [start]
            while todo:
                x, y = todo.pop()
                if cell(x, y) in (DOOR, EXIT):
                    continue                            # (stepping on it leaves)
                for dx, dy in WALK:
                    c = (x + dx, y + dy)
                    if c not in seen and c not in at and cell(*c) in (OPEN, DOOR, EXIT):
                        seen.add(c)
                        todo.append(c)
            return frozenset(seen)

        outs = ways_out()
        leave = {c for o in outs for c in o}
        first = tuple(sorted(blocks))
        todo, after, solved, shut = [], {}, set(), []
        for o in outs:
            for c in o:                                 # (stairs: you stand on them, or just above, when you come in)
                spots = [c] if cell(*c) == OPEN else [(c[0] + dx, c[1] + dy) for dx, dy in WALK if cell(c[0] + dx, c[1] + dy) == OPEN]
                for s in spots:
                    if s not in first:
                        todo.append((first, region(s, first)))
        while todo:
            state = todo.pop()
            if state in after:
                continue
            at, reach = state
            after[state] = []
            if not reach & leave:
                shut.append(state)
            if switches and all(s in at for s in switches):
                solved.add(state)
                continue
            for b in at:
                if b in switches:
                    continue                            # locked on
                for dx, dy in DIRS:
                    stand, to = (b[0] - dx, b[1] - dy), (b[0] + dx, b[1] + dy)
                    if stand in reach and cell(*stand) == OPEN and cell(*to) == OPEN and to not in at:
                        now = tuple(sorted(set(at) - {b} | {to}))
                        nxt = (now, region(stand, now))
                        after[state].append(nxt)
                        todo.append(nxt)
        can = set(solved)                               # what a solution can still be reached from
        grew = True
        while grew:
            grew = False
            for s, ns in after.items():
                if s not in can and any(x in can for x in ns):
                    can.add(s)
                    grew = True
        print(f"{name} (map {n}): {len(outs)} ways out, {len(after)} positions, {len(solved)} solved, "
              f"{len(after) - len(can)} need the room reset, {len(shut)} shut the hero in")
        for at, reach in shut[:4]:
            print('   shut in: blocks at', at, 'hero in', sorted(reach)[:8])
        if solves and not solved or shut:
            bad += 1
    print('ok   ' if found and not bad else 'FAIL ', f'{found} push-block rooms, {bad} with a problem')
    return 1 if bad or not found else 0


if __name__ == '__main__':
    sys.exit(main())
