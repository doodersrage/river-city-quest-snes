#!/usr/bin/env python3
"""Make a save with a ROM, for the play test to load with every later one (tools/saves/): no change may break it.
Every field that can hold one gets a value of its own, so a field that moved can't go unnoticed.
Usage: savefixture.py RiverCityQuest.sfc RiverCityQuest.sym <name>     -> tools/saves/<name>.srm and <name>.json"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sneslab import Lab, travel

# name: how many bytes, and the first value (the next ones count up from it). What the game itself changes or
# checks on the way in (health, where you are, the clock...) is left as it is.
FIELDS = {'roomBraz': (79, 1), 'keys': (8, 1), 'chestOpen': (6, 0xA1), 'linkOpen': (3, 0xB1), 'pickupGot': (2, 0xC1),
          'loreRead': (9, 0x11), 'fishN': (5, 0x21), 'photoGot': (4, 0x31), 'secretGot': (4, 0x41), 'foodN': (5, 2),
          'powder': (1, 13), 'eqItem': (1, 2), 'balls': (1, 23), 'capBalls': (1, 50), 'capPowder': (1, 16), 'pieces': (1, 3),
          'tradeItem': (1, 2), 'keystones': (1, 5), 'frogs': (1, 4), 'cards': (2, 0x05), 'hasHook': (1, 1), 'hasPowder': (1, 1),
          'hasLantern': (1, 1), 'hasBug': (1, 1), 'hasBalls': (1, 1), 'hasKayak': (1, 1), 'hasRod': (1, 1), 'hasCamera': (1, 1),
          'gameWon': (1, 1), 'medals': (1, 0x2A), 'dogName': (1, 3), 'cookedBits': (1, 5), 'ngLevel': (1, 1), 'eqItemY': (1, 1)}
# saved as they are
PLAIN = {'roomFlags': 79, 'heroName': 9, 'coins': 2, 'hpMax': 1, 'curMap': 1, 'pins': 2, 'awardGot': 4, 'dayNum': 2}


def read(lab):
    return {n: [lab.ram(n, 1, False, i) for i in range(k)] for n, k in
            list((n, f[0]) for n, f in FIELDS.items()) + list(PLAIN.items())}


def continue_slot1(lab):
    """From power-on: slot 1, CONTINUE."""
    lab.run(None, 150); lab.press('A', 30); lab.press('A', 120); lab.run(None, 120)


def main():
    rom, sym, name = sys.argv[1:4]
    here = os.path.dirname(os.path.abspath(__file__))
    lab = Lab(rom, sym, os.path.dirname(here))
    lab.run(None, 150); lab.press('A', 60); lab.press('START', 120); lab.run(None, 200)

    def close():
        for _ in range(60):
            if not lab.ram('boxState'): break
            lab.press('A', 6)
    close(); lab.run(None, 10); lab.poke('tipEnc', 0); close()
    travel(lab, lab.map_named('Carytown'), close); lab.run(None, 60); close()
    for i in range(79): lab.poke('roomFlags', lab.ram('roomFlags', 1, False, i) | (0 if i == 35 else (i * 7 + 1) & 0x17), i)
    for n, (k, v) in FIELDS.items():
        for i in range(k): lab.poke(n, (v + i) & 0xFF, i)
    lab.poke('coins', 0x39); lab.poke('coins', 1, 1)
    travel(lab, lab.map_named('The Fan'), close)      # (arriving saves)
    lab.run(None, 120)
    lab.power_cycle()
    continue_slot1(lab)
    if lab.ram('saveSlot') != 1: raise SystemExit("the save didn't load")
    got = read(lab)
    for n, (k, v) in FIELDS.items():
        want = [(v + i) & 0xFF for i in range(k)]
        if got[n] != want: print(f'  note: {n} came back as {got[n]}, not {want} (the game changed it on the way)')
    lab.data.update_ram()
    os.makedirs(f'{here}/saves', exist_ok=True)
    open(f'{here}/saves/{name}.srm', 'wb').write(bytes(lab.data.memory.blocks[0x700000])[:8192])
    json.dump(got, open(f'{here}/saves/{name}.json', 'w'), indent=1)
    print(f"saves/{name}: {sum(map(len, got.values()))} bytes in {len(got)} fields")


if __name__ == '__main__':
    main()
