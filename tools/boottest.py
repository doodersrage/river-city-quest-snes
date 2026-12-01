#!/usr/bin/env python3
"""Play the ROM in the snes9x core and check each stage still works. Saves screenshots.
Usage: boottest.py RiverCityQuest.sfc RiverCityQuest.sym <out-dir>"""
import os, sys, json
import numpy as np
from sneslab import Lab, travel, _neighbours

rom, sym, out = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(out, exist_ok=True)
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True


def check(cond, msg):
    global ok
    print(('ok   ' if cond else 'FAIL ') + msg)
    ok &= bool(cond)


def colours(when):
    """Stage 22c: the window's gradient came on too late in boss rooms and wrote stray colours."""
    obj, bg = lab.colour_errors()
    check(not obj and not bg, f"stage 22c: the colours are right {when} ({obj} of the sprites', {bg} of the room's wrong)")
    if lab.ram('boxState'):
        check(lab.ram('hdmaText') == 12, f'stage 22c: and the window has its gradient {when}')


def screen():
    return lab.emu.get_screen().astype(int)


def hero_name():
    return bytes(lab.ram('heroName', 1, index=i) for i in range(9)).split(b'\0')[0].decode('ascii', 'replace')


# Stage 11: the title screen, a new game in slot 1, and naming the hero.
lab = Lab(rom, sym, root)
lab.heal = True
lab.run(None, 150)
check(screen().std() > 10, 'boots to the title screen')
check(lab.ram('saveSlot') == 0 and lab.ram('curSong') == 7, f"no slot chosen yet, the title song plays ({lab.ram('curSong')})")
lab.screenshot(f'{out}/0-title.png')
lab.press('A', 60)                       # slot 1 is empty: name entry
for b in 'BBBB':                         # RORY out
    lab.press(b, 8)
for b in ['A', 'RIGHT', 'RIGHT', 'RIGHT', 'A', 'LEFT', 'LEFT', 'LEFT', 'A']:   # A, D, A
    lab.press(b, 8)
lab.screenshot(f'{out}/0-name.png')
lab.press('START', 120)
check(hero_name() == 'Ada', f'the hero is named ({hero_name()!r})')
check(lab.ram('saveSlot') == 1, 'the new game is in slot 1')
check(lab.ram('boxState') != 0, 'the opening is read')
lab.run(None, 200)
lab.screenshot(f'{out}/0-intro.png')
for _ in range(40):
    if not lab.ram('boxState'):
        break
    lab.press('A', 6)
check(lab.ram('boxState') == 0, 'the opening pages through')
lab.run(None, 10)
check(lab.ram('tipEnc') == 1 and lab.ram('tipShown') == 1, 'stage 15c: a new game shows its first tip (paged through with the opening)')
lab.screenshot(f'{out}/0-tip.png')
lab.poke('tipEnc', 0)                    # (the rest of the run is scripted: no more tips)
for _ in range(20):
    if not lab.ram('boxState'): break
    lab.press('A', 6)

# Stage 1: boot, walk, change neighborhood.
lab.run(None, 30)
check(screen().std() > 10, 'boots to a drawn map')
SONG = {1: 'town', 2: 'south', 3: 'dungeon', 4: 'boss', 5: 'forge', 6: 'win', 8: 'night', 9: 'park', 10: 'jazz', 11: 'grave'}
def song():
    return SONG.get(lab.ram('curSong'), lab.ram('curSong'))
check(song() == 'town', f'the town theme plays ({song()})')
check(lab.map == 11, f'starts in the Fan (map {lab.map})')
lab.screenshot(f'{out}/1-the-fan.png')

# Stage 2: read the Arthur Ashe marker (cell 7,10) from the path above it.
lab.walk_to_cell(7, 9)
lab.face('down')
before = screen()
lab.press('A', 70)
check(lab.ram('boxState') != 0, 'A on a marker opens the text box')
check(np.abs(screen() - before).mean() > 3, 'the box is drawn on screen')
lab.screenshot(f'{out}/2-reading.png')
for _ in range(12):
    if lab.ram('boxState') == 0:
        break
    lab.press('A', 4)
check(lab.ram('boxState') == 0, 'A pages through and closes the box')

# Stage 2: talk to the Runner (cell 26,6) from below; he should turn to face us.
lab.walk_to_cell(26, 7)
lab.face('up')
lab.press('A', 60)
check(lab.ram('boxState') != 0, 'A next to a person starts a conversation')
check(lab.ram('npcDir', 1, index=1) == 0, 'the person turns to face the hero')
lab.screenshot(f'{out}/3-talking.png')
while lab.ram('boxState'):
    lab.press('A', 4)

# Stage 3: the HUD, a fight, and the spin attack.
check(lab.ram('hpMax') == 6 and 0 < lab.ram('hp') <= 6, f"three hearts in the HUD ({lab.ram('hp')}/6 health after the walk)")
alive = [k for k in range(lab.ram('enCount')) if lab.enemy(k)['alive']]
check(len(alive) > 0, f'enemies are out in the Fan ({len(alive)})')
used = None
for target in sorted(alive, key=lambda k: abs(lab.enemy(k)['x'] - lab.pos[0]) + abs(lab.enemy(k)['y'] - lab.pos[1])):
    used = lab.fight(target)     # (one that dodges somewhere we can't reach: try the next)
    if used is not None: break
check(used is not None, f'the paddle beats a {["rat","squirrel","goose","scooter","crab","bat","ghost"][lab.enemy(target)["type"]]} ({used} frames)')
check(lab.ram('partAny') == 1, 'stage 15b: it goes up in a puff')
lab.screenshot(f'{out}/4-fight.png')
for _ in range(4):                     # a rat bumping you cancels the charge: try again
    lab.run('A', 1); lab.run('A', 70)
    if lab.ram('charging') == 1 and lab.ram('charge') >= 40: break
    lab.run(None, 30)
check(lab.ram('charging') == 1 and lab.ram('charge') >= 40, 'holding A charges a spin')
lab.run(None, 3)
check(lab.ram('spin') > 0, 'letting go spins')
check(9 <= lab.ram('heroShown') <= 11, f"stage 15b: the hero in a swing pose ({lab.ram('heroShown')})")
lab.screenshot(f'{out}/5-spin.png')
lab.run(None, 30)

# Stage 4: cut the bush hiding the Fan's chest, open it.
came_in = set()
def boss_comes_in():
    """Stage 24: a boss is on its way in: watch it (and check it, the first time for each)."""
    t, pos, hp, bhp = lab.ram('bossType'), lab.pos, lab.ram('hp'), lab.ram('bossHp')
    start, sizes, layers, wrapped, wrong, top = lab.ram('bossIn'), [], set(), 0, 0, 999
    for f in range(400):
        if lab.ram('bossIn') <= 4: break
        lab.run('LEFT+A' if f & 1 else 'LEFT', 1)
        m, y = lab.ram('mosWant'), lab.shown_scroll()[1]
        if m:
            sizes.append(m >> 4)
            layers.add(m & 15)
        top = min(top, y)
        if lab.pos[1] * 2 - y > 250 and min(lab.oam(13)[1], lab.oam(14)[1]) < 200: wrapped += 1
        if f % 10 == 0: wrong += sum(lab.stream_errors(True))
    still = lab.pos == pos and lab.ram('hp') == hp and lab.ram('bossHp') == bhp
    lab.run(None, 30)
    if t in came_in: return
    came_in.add(t)
    check(start > 60 and sizes and layers == {2} and all(b <= a for a, b in zip(sizes, sizes[1:])) and not lab.ram('mosWant'),
          f'stage 24: boss {t} comes in out of big blocks, only its own layer (from {sizes[:1]}, layers {layers})')
    check(still and not wrapped and not wrong,
          f'stage 24: and the hero just watches: still and unhurt {still}, {wrapped} frames wrapped to the top, {wrong} wrong tiles (camera up to {top})')


def close_box():
    for _ in range(60):
        if not lab.ram('boxState'):
            if lab.ram('bossOn') and lab.ram('bossIn') > 4: boss_comes_in()
            return
        # a question (stage 10's challenge offers): B says "not now"
        lab.press('B' if lab.ram('boxState') in (6, 8, 9, 10, 11, 12) else 'A', 6)   # a question, or a list (A opens what's on it): B backs out

def grid_cell(x, y):
    r, o = lab.vram_wram()[1], lab.sym['sGrid'] - 0x7E0000 + 2 * (y * lab.ram('mapW') + x)
    return r[o] | r[o + 1] << 8

lab.walk_to_cell(3, 20)
lab.face('left')
_g = grid_cell(2, 20)
lab.press('A', 20)
check(lab.ram('colRam', 1, False, 20 * 32 + 2) == 0, 'the paddle cuts a bush')
check(grid_cell(2, 20) != _g and lab.stream_errors(True) == (0, 0), 'stage 16: and it goes from the screen too')
lab.run('LEFT', 12)
lab.run(None, 2)
lab.face('left')
coins = lab.ram('coins', 2)
_g = grid_cell(1, 20)
lab.press('A', 60)
check(grid_cell(1, 20) != _g and lab.stream_errors(True) == (0, 0), 'stage 17: an opened chest shows open, behind its window')
check(lab.ram('coins', 2) == min(999, coins + 50), f'the hidden chest holds 50 coins ({coins} -> {lab.ram("coins", 2)})')
lab.screenshot(f'{out}/6-chest.png')
close_box()

# Stage 22b: what 816-tcc's "|| !" broke. (From here and back, so nothing after it changes.)
_st = lab.emu.get_state()
lab.poke('dogName', 1)
_n, _t = 0, lab.ram('toastT', 2)
for _ in range(1000):
    for k in range(6): lab.poke('enAlive', 0, k)
    lab.run(None, 1)
    if lab.ram('toastT', 2) > _t: _n += 1
    _t = lab.ram('toastT', 2)
check(lab.ram('awardGot', 1, False, 2) & 16 and _n <= 2, f'stage 22b: an award comes once ({_n} banners in 1000 frames; it was one every 200)')
lab.emu.set_state(_st); lab.run(None, 1)
lab.poke('hasHook', 1); lab.poke('eqItem', 1); lab.poke('inv', 255)
for k in range(6): lab.poke('enAlive', 0, k)
lab.face('right'); lab.wait_ready(); lab.press('B', 1)   # (the chest is on the left: it would stop at once)
_out = 0
for _ in range(150):
    lab.run(None, 1)
    _out = max(_out, sum(lab.ram('oamShown', 1, False, 64 + k) > 0 for k in range(14)))
    if _out and not lab.ram('hookSt'): break
lab.run(None, 60)   # (and any sparks have gone)
check(_out > 1 and not any(lab.ram('oamShown', 1, False, 64 + k) for k in range(14)), f'stage 22b: nothing of the hook is left on the screen ({_out} sprites while it was out)')
lab.emu.set_state(_st); lab.run(None, 1)
lab.poke('inv', 255)
travel(lab, lab.map_named('Broad Street'), close_box)
check(not any(lab.ram('pkKind', 1, False, k) == 19 for k in range(10)), "stage 22b: the curator's paintings aren't out before she asks")
lab.emu.set_state(_st); lab.run(None, 1)

# Stage 4: in and out of the row house.
lab.walk_to_cell(4, 17)
lab.run('UP', 30)
lab.run(None, 40)
check(lab.map == lab.map_named('Your Row House'), f'the door leads into your row house (map {lab.map})')
lab.screenshot(f'{out}/7-row-house.png')
lab.walk_to_cell(7, 8)
lab.run('DOWN', 40)
lab.run(None, 40)
check(lab.map == 11 and abs(lab.pos[0] - 72) < 24 and abs(lab.pos[1] - 280) < 24, f'the stairs lead back out to the Fan, by the door (map {lab.map}, {lab.pos})')  # a rat may bump you

# Stage 4: Carytown Goods. Buy a heart charm.
lab.walk_to_cell(0, 11)
lab.run('LEFT', 30)
lab.run(None, 40)
check(lab.map == 10, f'west into Carytown (map {lab.map})')
lab.walk_to_cell(6, 17)
lab.run('UP', 30)
lab.run(None, 40)
check(lab.map == lab.map_named('Carytown Goods'), f'into Carytown Goods (map {lab.map})')
lab.walk_to_cell(8, 5)
lab.face('up')
lab.press('A', 10)
check(lab.ram('boxState') == 4, 'talking across the counter opens the shop')
for _ in range(8):
    lab.press('DOWN', 3)
lab.screenshot(f'{out}/8-shop.png')
coins = lab.ram('coins', 2)
lab.press('A', 60)
check(lab.ram('hpMax') == 8 and lab.ram('coins', 2) == coins - 15, f'a heart charm for 15 coins (hearts {lab.ram("hpMax") // 2}, coins {lab.ram("coins", 2)})')
lab.press('A', 10)
lab.press('B', 10)
check(lab.ram('boxState') == 0, 'B leaves the shop')
lab.walk_to_cell(7, 8)
lab.run('DOWN', 40)
lab.run(None, 40)
lab.walk_to_cell(31, 11)
lab.run('RIGHT', 30)
lab.run(None, 40)
check(lab.map == 11, f'back east to the Fan (map {lab.map})')

# Stage 1: walk off the south edge into Hollywood Cemetery.
lab.walk_to_cell(16, 21)
lab.run('DOWN', 60)
lab.run(None, 40)
check(lab.map == 17, f'walked south into Hollywood Cemetery (map {lab.map})')
lab.screenshot(f'{out}/9-hollywood-cemetery.png')

# Stage 5: Tredegar Iron Works, start to finish.
def clear_room():
    start = lab.map
    missed = set()
    for _ in range(24):
        alive = [k for k in range(lab.ram('enCount')) if lab.enemy(k)['alive']]
        if not alive:
            break
        tries = [k for k in alive if k not in missed]
        if not tries:
            # everything left is out of reach (a bat over a pit): give it time to drift back
            missed.clear()
            lab.run(None, 90)
            continue
        x, y = lab.pos
        k = min(tries, key=lambda k: abs(lab.enemy(k)['x'] - x) + abs(lab.enemy(k)['y'] - y))
        m0 = lab.map
        if lab.fight(k, 600) is None:
            missed.add(k)
        if lab.map != m0:
            # knocked out of the room: step straight back in
            nb = _neighbours(root)
            back = next((k2 for d, k2 in (('N', 'UP'), ('S', 'DOWN'), ('W', 'LEFT'), ('E', 'RIGHT')) if nb[d][lab.map] == m0), 'UP')  # out the exit: back up through the door
            for _ in range(3):
                close_box(); lab.run(back, 30); lab.run(None, 40)
                if lab.map == m0: break
        if lab.ram('hp') <= 2:
            lab.poke('hp', lab.ram('hpMax'))  # this test checks the dungeon, not our dodging
    return lab.map == start and not any(lab.enemy(k)['alive'] for k in range(lab.ram('enCount')))

lab.walk_to_cell(28, 17)
lab.run('UP', 20)
for _ in range(150):   # (until the room is in and faded up)
    if lab.map == lab.map_named('Foundry Gate') and lab.ram('dentMap') == lab.map: break
    lab.run(None, 1)
lab.run(None, 10)
check(lab.map == lab.map_named('Foundry Gate') and lab.ram('dentMap') == lab.map, 'the Tredegar door leads into the Foundry Gate')
check(song() == 'forge', f'the ironworks play the forge theme ({song()})')
_cr = clear_room()
check(_cr and lab.ram('roomFlags', 1, False, lab.map) & 1, 'the Foundry Gate is cleared')
lab.walk_to_cell(14, 5)
lab.run('RIGHT', 40)
lab.run(None, 40)
check(lab.map == lab.map_named('Pattern Shop'), 'east into the Pattern Shop')
check(clear_room(), 'the Pattern Shop is cleared')
lab.walk_to_cell(4, 4)
lab.face('up')
lab.press('A', 60)
check(lab.ram('hasHook') == 1, 'a chest appears with the Grappling Hook')
lab.screenshot(f'{out}/10-grappling-hook.png')
close_box()
lab.walk_to_cell(12, 6)
lab.face('up')
lab.press('B', 50)
check(lab.pos == (200, 56), f'the hook pulls you across the pit to the post ({lab.pos})')
lab.walk_to_cell(11, 3)
lab.face('up')
lab.press('A', 60)
close_box()
area = lab.ram('roomArea')
check(lab.ram('keys', 1, False, area) == 1, 'a small key')
lab.walk_to_cell(12, 3)
lab.face('down')
lab.press('B', 50)
lab.walk_to_cell(1, 5)
lab.run('LEFT', 40)
lab.run(None, 40)
lab.walk_to_cell(7, 1)
lab.run('UP', 10)
check(lab.ram('keys', 1, False, area) == 0 and lab.ram('colRam', 1, False, 7) == 0, 'the key opens the locked door')
lab.run('UP', 40)
lab.run(None, 40)
check(lab.map == lab.map_named('Casting Floor'), 'north into the Casting Floor')
check(clear_room() and lab.ram('colRam', 1, False, 7) == 0, 'clearing it opens the gate')
lab.walk_to_cell(7, 7)
lab.face('up')
lab.press('B', 50)
lab.walk_to_cell(7, 1)
lab.run('UP', 40)
lab.run(None, 60)
for _ in range(60):   # (his words open as the fade ends, about now)
    if lab.ram('boxState'): break
    lab.run(None, 1)
check(lab.map == lab.map_named('Furnace Hall') and lab.ram('boxState'), 'the Iron Foreman wakes up')
check(song() == 'boss', f'the boss theme ({song()})')
close_box()
lab.run(None, 4)   # (the game has to go on a step or two: it was marked then)
check(lab.ram('bossOn') and not lab.ram('roomFlags', 1, False, lab.map) & 1, 'stage 22b: the room is not marked cleared with the boss there')
lab.screenshot(f'{out}/11-iron-foreman.png')
hpmax_before_foreman = lab.ram('hpMax')
clanked = stunned = False
def poke16(name, v):
    lab.poke(name, v & 0xFF, 0); lab.poke(name, (v >> 8) & 0xFF, 1)
for t in range(9000):
    if t >= 3000 and t % 1500 == 0 and lab.ram('bossState') != 2:
        # the bot hasn't managed it: line the two of you up in the middle of the hall and hook him
        poke16('bossX', 160 * 16); poke16('bossY', 88 * 16); lab.poke('bossState', 0)
        poke16('px', 104); poke16('py', 80)
        lab.face('right'); lab.press('B', 30)
    if t == 6000 and lab.ram('bossOn'):
        lab.poke('bossHp', 1)   # the fight's been checked: finish him
    if lab.ram('boxState'):
        break
    if not lab.ram('bossOn'):
        break
    if lab.ram('hp') <= 2:
        lab.poke('hp', lab.ram('hpMax'))
    bx, by = lab.ram('bossX', 2, True) >> 4, lab.ram('bossY', 2, True) >> 4
    x, y = lab.pos
    dx, dy = bx - x, (by - 8) - y
    if lab.ram('bossState') == 2:
        stunned = True
        if abs(dx) + abs(dy) < 22 and (abs(dx) < 10 or abs(dy) < 12):
            lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) >= abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
            lab.press('A', 12)
        else:
            lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) > abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
    else:
        # hook him from the side, keeping both of you in the middle of the hall
        want_x = bx - 48 if bx > 128 else bx + 48
        want_y = by - 8
        if abs(y - want_y) > 4:
            lab.run('DOWN' if want_y > y else 'UP', 1)
        elif abs(x - want_x) > 6:
            lab.run('RIGHT' if want_x > x else 'LEFT', 1)
        else:
            lab.run('RIGHT' if bx > x else 'LEFT', 1)
            lab.press('B', 3)
check(stunned, 'the hook rips the Foreman\'s chest plate loose')
lab.run(None, 30)
lab.screenshot(f'{out}/12-foreman-beaten.png')
colours('after the Iron Foreman')
check(not lab.ram('bossOn') and lab.ram('roomFlags', 1, False, lab.map) & 2, 'the Iron Foreman is beaten')
close_box()
lab.run(None, 10)
check(song() == 'forge', f'and back to the forge theme once its last words are read ({song()})')
lab.wait_ready()   # (the forge theme loads first)
hpmax = hpmax_before_foreman   # (the fight may already have walked over the container)
try:
    lab.walk_to_cell(9, 3)      # the container is at (144, 80); walking past it picks it up
except RuntimeError:
    pass
close_box()
if lab.ram('hpMax') == hpmax:
    lab.walk_to_cell(9, 3)
    lab.wait_ready()
    for _ in range(40):
        if lab.ram('boxState'):
            break
        lab.run('DOWN', 1)
    lab.run(None, 30)
check(lab.ram('hpMax') == hpmax + 2, 'he leaves a heart container')
close_box()
lab.walk_to_cell(7, 7)
lab.run('DOWN', 30)
lab.run(None, 60)
check(lab.map == 17 and lab.ram('dentMap') == 255, 'the stairs lead back out to Hollywood Cemetery')

# Stage 6: the Belle Isle Quarry, Blasting Powder and Old Snapper.
travel(lab, lab.map_named('Belle Isle'), close_box)
lab.walk_to_cell(19, 6)
lab.run('UP', 20)
lab.run(None, 70)
check(lab.map == lab.map_named('Quarry Floor'), 'east to Belle Isle and down into the quarry')
check(clear_room(), 'the Quarry Floor is cleared')
lab.walk_to_cell(12, 4)
lab.face('up')
lab.press('A', 60)
close_box()
lab.walk_to_cell(7, 1)
lab.run('UP', 10)
lab.run('UP', 40)
lab.run(None, 40)
check(lab.map == lab.map_named('Powder Store'), 'its key opens the way north to the Powder Store')
check(clear_room(), 'the Powder Store is cleared')
lab.walk_to_cell(3, 3)
lab.face('up')
lab.press('A', 60)
check(lab.ram('hasPowder') == 1 and lab.ram('powder') == 8 and lab.ram('eqItem') == 2, 'Blasting Powder, 8 kegs, ready on B')
lab.screenshot(f'{out}/13-blasting-powder.png')
close_box()
lab.walk_to_cell(13, 5)
lab.face('right')
lab.press('B', 2)
check(lab.ram('powder') == 7 and lab.ram('bombOn'), 'B sets down a keg')
lab.walk_to_cell(9, 5)
lab.run(None, 90)
check(all(lab.ram('colRam', 1, False, y * 32 + 15) == 0 for y in (4, 5, 6)), 'the keg blows the cracked wall open')
lab.walk_to_cell(14, 5)
lab.run('RIGHT', 30)
lab.run(None, 80)
check(lab.map == lab.map_named('Quarry Pond') and lab.ram('boxState'), 'Old Snapper stirs in the Quarry Pond')
close_box()
stunned = False
for _ in range(8000):
    if lab.ram('boxState') or not lab.ram('bossOn'):
        break
    if lab.ram('hp') <= 2:
        lab.poke('hp', lab.ram('hpMax'))
    bx, by = lab.ram('bossX', 2, True) >> 4, lab.ram('bossY', 2, True) >> 4
    st = lab.ram('bossState')
    x, y = lab.pos
    dx, dy = bx - x, (by - 6) - y
    if st == 2:            # stunned against the wall: paddle him
        stunned = True
        if abs(dx) + abs(dy) < 24 and (abs(dx) < 12 or abs(dy) < 12):
            lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) >= abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
            lab.press('A', 10)
        else:
            lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) > abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
    elif st in (1, 3):     # winding up or charging: step out of his line
        lab.run('UP' if y > 88 else 'DOWN', 1)
    else:                  # wait on his row with a wall behind you
        want_x = bx - 56 if bx > 128 else bx + 56
        if abs(y - by) > 3:
            lab.run('DOWN' if by > y else 'UP', 1)
        elif abs(x - want_x) > 4:
            lab.run('RIGHT' if want_x > x else 'LEFT', 1)
        else:
            lab.run(None, 1)
check(stunned, 'Old Snapper charges into the wall and stuns himself')
check(not lab.ram('bossOn') and lab.ram('roomFlags', 1, False, lab.map) & 2, 'Old Snapper is beaten')
lab.run(None, 30)
lab.screenshot(f'{out}/14-old-snapper-beaten.png')
colours('after Old Snapper')
close_box()
hpmax = lab.ram('hpMax')
for c in [(7, 4), (9, 4), (7, 4), (9, 4)]:   # twice round: a pickup text box can cut a walk short
    try:
        lab.walk_to_cell(*c)
    except RuntimeError:
        pass
    close_box()
    lab.run('DOWN', 4)
    lab.run(None, 20)
    close_box()
check(lab.ram('keystones') == 1, 'the Granite Keystone (1 of 4)')
check(lab.ram('hpMax') == hpmax + 2, 'and a heart container')
lab.walk_to_cell(7, 7)
lab.run('DOWN', 30)
lab.run(None, 60)
check(lab.map == 18, 'the stairs lead back up to Belle Isle')
lab.walk_to_cell(0, 10)
lab.run('LEFT', 30)
lab.run(None, 40)
check(lab.map == 17, 'west again to Hollywood Cemetery')

# Stage 6: the Gas Lantern from the Archivist in Capitol Square.
def equip(item):
    lab.wait_ready()   # (a map or its song may still be loading)
    for _ in range(4):
        if lab.ram('eqItem') == item:
            return True
        lab.press('SELECT', 2)
    return lab.ram('eqItem') == item

lab.walk_to_cell(15, 0)
lab.run('UP', 30)
lab.run(None, 40)
lab.walk_to_cell(31, 10)
lab.run('RIGHT', 30)
lab.run(None, 40)
check(lab.map == 12, 'north to the Fan, east to Capitol Square')
lab.walk_to_cell(7, 8)
lab.face('up')
lab.press('A', 60)
lab.screenshot(f'{out}/15-archivist.png')
close_box()
check(lab.ram('hasLantern') == 1 and lab.ram('eqItem') == 3, 'the Archivist hands over the Gas Lantern')
lab.walk_to_cell(0, 10)
lab.run('LEFT', 30)
lab.run(None, 40)
lab.walk_to_cell(15, 21)
lab.run('DOWN', 30)
lab.run(None, 40)
check(lab.map == 17, 'back to Hollywood Cemetery')

# Stage 6: blast the rubble off the pyramid door; the Pyramid and the Wraith.
check(equip(2), 'SELECT switches B to the powder')
lab.walk_to_cell(21, 7)
lab.face('up')
lab.press('B', 2)
lab.walk_to_cell(21, 10)
lab.run(None, 90)
check(lab.ram('colRam', 1, False, 5 * 32 + 21) == 2, 'a keg clears the rubble from the pyramid door')
lab.walk_to_cell(21, 6)
lab.run('UP', 20)
lab.run(None, 70)
check(lab.map == lab.map_named('Hall of Lamps'), 'into the pyramid: the Hall of Lamps')
equip(3)
for cx, cy, d in [(3, 3, 'up'), (12, 3, 'up'), (12, 6, 'down'), (3, 6, 'down')]:
    lab.walk_to_cell(cx, cy)
    lab.face(d)
    lab.press('B', 4)
    if lab.ram('hp') <= 2:
        lab.poke('hp', lab.ram('hpMax'))
check(lab.ram('roomBraz', 1, False, lab.map) == 15, 'the lantern lights all four braziers')
check(lab.ram('colRam', 1, False, 7) == 0, 'and the gate opens')
lab.screenshot(f'{out}/16-hall-of-lamps.png')
lab.walk_to_cell(7, 1)
lab.run('UP', 40)
lab.run(None, 40)
check(lab.map == lab.map_named('Burial Vault') and clear_room(), 'the Burial Vault is cleared')
lab.walk_to_cell(8, 3)
lab.face('up')
lab.press('A', 60)
close_box()
check(lab.ram('hasShield') == 1, 'a chest appears with the Cast-Iron Shield')
lab.walk_to_cell(14, 5)
lab.run('RIGHT', 40)
lab.run(None, 40)
check(lab.map == lab.map_named('Ossuary') and clear_room(), 'east, the Ossuary is cleared')
lab.walk_to_cell(12, 3)
lab.face('up')
lab.press('A', 60)
close_box()
lab.walk_to_cell(7, 9)
lab.run('DOWN', 10)
lab.run('DOWN', 40)
lab.run(None, 60)
check(lab.map == lab.map_named('Heart of the Pyramid') and lab.ram('boxState'), 'its key opens the Heart of the Pyramid')
close_box()
lab.walk_to_cell(8, 7)
vis_seen = refl_seen = False
for _ in range(9000):
    if lab.ram('boxState') or not lab.ram('bossOn'):
        break
    if lab.ram('hp') <= 2:
        lab.poke('hp', lab.ram('hpMax'))
    bx, by = lab.ram('bossX', 2, True) >> 4, lab.ram('bossY', 2, True) >> 4
    x, y = lab.pos
    if any(lab.ram('shotRefl', 1, False, k) and lab.ram('shotOn', 1, False, k) for k in range(10)):
        refl_seen = True
    if lab.ram('bossVis'):
        vis_seen = True
        dx, dy = bx - x, (by - 4) - y
        if abs(dx) < 10 and abs(dy) < 22:
            lab.run('UP' if dy < 0 else 'DOWN', 1)
            lab.press('A', 10)
        else:
            lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) >= 10 else ('UP' if dy < 0 else 'DOWN'), 1)
    elif y < 120:
        lab.run('DOWN', 1)
    elif abs(x - 128) > 4:
        lab.run('RIGHT' if x < 128 else 'LEFT', 1)
    elif lab.ram('heroDir') != 1:
        lab.face('up')         # stand facing it: the shield turns its orbs back
    else:
        lab.run(None, 1)
check(refl_seen, 'the shield sends an orb back at the Wraith')
check(vis_seen, 'its own orb makes the Wraith solid')
check(not lab.ram('bossOn') and lab.ram('roomFlags', 1, False, lab.map) & 2, 'the Wraith is beaten')
lab.run(None, 30)
close_box()
hpmax = lab.ram('hpMax')
for c in [(7, 4), (9, 4), (7, 4), (9, 4)]:   # twice round: a pickup text box can cut a walk short
    try:
        lab.walk_to_cell(*c)
    except RuntimeError:
        pass
    close_box()
    lab.run('DOWN', 4)
    lab.run(None, 20)
    close_box()
lab.screenshot(f'{out}/17-wraith-beaten.png')
colours('after the Wraith')
check(lab.ram('keystones') == 3, 'the Iron Keystone (2 of 4)')
check(lab.ram('hpMax') == hpmax + 2, 'and a heart container')
lab.walk_to_cell(7, 7)
lab.run('DOWN', 30)
lab.run(None, 60)
check(lab.map == 17, 'the stairs lead back out to Hollywood Cemetery')

# Stage 6: the Poe Museum cellar, the Gold-Bug and the Raven.
lab.walk_to_cell(15, 0)
lab.run('UP', 30)
lab.run(None, 40)
lab.walk_to_cell(31, 10)
lab.run('RIGHT', 30)
lab.run(None, 40)
lab.walk_to_cell(31, 10)
lab.run('RIGHT', 30)
lab.run(None, 40)
check(lab.map == lab.map_named('Shockoe Bottom'), 'through the Fan and Capitol Square to Shockoe Bottom')
for _ in range(5):                       # (after dark a bat can knock you off the doorstep)
    if lab.map != lab.map_named('Shockoe Bottom'): break
    lab.walk_to_cell(5, 18)
    lab.run('UP', 20)
    lab.run(None, 70)
check(lab.map == lab.map_named('Cellar Stair') and clear_room(), 'down the Cellar Stair of the Poe Museum')
lab.walk_to_cell(14, 5)
lab.run('RIGHT', 40)
lab.run(None, 40)
clear_room()
equip(3)
for cx, cy, d in [(4, 3, 'up'), (11, 3, 'up'), (13, 6, 'down')]:
    lab.walk_to_cell(cx, cy)
    lab.face(d)
    lab.press('B', 4)
check(lab.map == lab.map_named('Wine Cellar') and lab.ram('roomBraz', 1, False, lab.map) == 7, 'the Wine Cellar: three braziers lit')
lab.walk_to_cell(8, 6)
lab.face('down')
lab.press('A', 60)
close_box()
check(lab.ram('keys', 1, False, lab.ram('roomArea')) == 1, 'and its key chest appears')
lab.walk_to_cell(1, 5)
lab.run('LEFT', 40)
lab.run(None, 40)
lab.walk_to_cell(7, 1)
lab.run('UP', 10)
lab.run('UP', 40)
lab.run(None, 40)
check(lab.map == lab.map_named("Raven's Study") and clear_room(), "the Raven's Study is cleared")
lab.walk_to_cell(8, 4)
lab.face('up')
lab.press('A', 60)
lab.screenshot(f'{out}/19-gold-bug.png')
close_box()
check(lab.ram('hasBug') == 1 and lab.ram('eqItem') == 5, 'a chest appears with the Gold-Bug')
lab.walk_to_cell(1, 5)
lab.run('LEFT', 40)
lab.run(None, 40)
check(lab.map == lab.map_named('Enchanted Garden'), 'west into the Enchanted Garden')
lab.walk_to_cell(12, 5)
lab.face('left')
lab.press('B', 8)
lab.screenshot(f'{out}/20-gold-bug-flying.png')
lab.run(None, 40)
close_box()
check(lab.ram('keys', 1, False, lab.ram('roomArea')) == 1, 'the Gold-Bug brings back the key from the island')
lab.walk_to_cell(14, 5)
lab.run('RIGHT', 40)
lab.run(None, 40)
lab.walk_to_cell(7, 1)
lab.run('UP', 10)
lab.run('UP', 40)
lab.run(None, 60)
check(lab.map == lab.map_named("The Raven's Roost") and lab.ram('boxState'), "the key opens the Raven's Roost")
close_box()
for _ in range(9000):
    if lab.ram('boxState') or not lab.ram('bossOn'):
        break
    if lab.ram('hp') <= 2:
        lab.poke('hp', lab.ram('hpMax'))
    bx, by = lab.ram('bossX', 2, True) >> 4, lab.ram('bossY', 2, True) >> 4
    x, y = lab.pos
    dx, dy = bx - x, (by - 4) - y
    if abs(dx) < 12 and abs(dy) < 24:
        lab.run('UP' if dy < 0 else 'DOWN', 1)
        lab.press('A', 8)
    elif abs(dx) < 22 and abs(dy) < 12:
        lab.run('RIGHT' if dx > 0 else 'LEFT', 1)
        lab.press('A', 8)
    else:
        lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) > abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
check(not lab.ram('bossOn') and lab.ram('roomFlags', 1, False, lab.map) & 2, 'the Raven is beaten')
lab.run(None, 30)
close_box()
hpmax = lab.ram('hpMax')
for c in [(7, 4), (9, 4), (7, 4), (9, 4)]:   # a pickup's text box can stop a walk short: go round twice
    try:
        lab.walk_to_cell(*c)
    except RuntimeError:
        pass
    close_box()
    lab.run('DOWN', 4)
    lab.run(None, 20)
    close_box()
    if lab.ram('keystones') == 7 and lab.ram('hpMax') > hpmax: break
lab.screenshot(f'{out}/21-raven-beaten.png')
colours('after the Raven')
check(lab.ram('keystones') == 7, 'the Brick Keystone (3 of 4)')
check(lab.ram('hpMax') == hpmax + 2, 'and a heart container')
lab.walk_to_cell(7, 7)
lab.run('DOWN', 30)
lab.run(None, 60)
check(lab.map == lab.map_named('Shockoe Bottom'), 'the stairs lead back up to Shockoe Bottom')
lab.walk_to_cell(0, 10)
lab.run('LEFT', 30)
lab.run(None, 40)
lab.walk_to_cell(0, 10)
lab.run('LEFT', 30)
lab.run(None, 40)
lab.walk_to_cell(15, 21)
lab.run('DOWN', 30)
lab.run(None, 40)
check(lab.map == 17, 'back west and south to Hollywood Cemetery')

# Stage 6: the trading quest, the kayak, the Carillon Key and the Carillon.
N = lab.map_named
def walk(cell):
    m0, outdoor = lab.map, lab.ram('mapW') == 32
    for _ in range(4):
        try:
            lab.walk_to_cell(*cell)
        except RuntimeError:
            close_box(); lab.run(None, 30)
        if lab.map != m0 and not outdoor:
            return          # walked out a door on purpose
        if lab.map != m0:   # knocked over an edge: come back
            close_box(); travel(lab, m0, close_box)
            continue
        if (lab.pos[0] // 16, lab.pos[1] // 16) == tuple(cell):
            return
    lab.walk_to_cell(*cell)
def talk_until(cell, d, done):
    for _ in range(4):
        walk(cell); lab.face(d); lab.press('A', 60); close_box()
        if done(): return
def push(start_cell, d, frames):
    walk(start_cell)
    for _ in range(frames):
        lab.run(d, 1)
        if lab.ram('hp') <= 2:
            lab.poke('hp', lab.ram('hpMax'))
    lab.run(None, 10)
travel(lab, N('Carytown'), close_box)
talk_until((25, 18), 'up', lambda: lab.ram('tradeItem') == 1)
check(lab.ram('tradeItem') == 1, 'a Carytown vendor hands over a melon')
travel(lab, N('Jackson Ward'), close_box)
talk_until((12, 4), 'up', lambda: lab.ram('tradeItem') == 2)
if lab.ram('tradeItem') != 2:   # say why
    print('  musician:', [(lab.ram('npcX', 2, True, k), lab.ram('npcY', 2, True, k)) for k in range(lab.ram('npcCount'))],
          'dir', lab.ram('heroDir'), 'atk', lab.ram('atk'), 'spin', lab.ram('spin'), 'kt', lab.ram('kt'), 'hook', lab.ram('hookSt'),
          'dash', lab.ram('dash'), 'charging', lab.ram('charging'), 'dying', lab.ram('dying'), 'melonTaken', lab.ram('melonTaken'), 'kayak', lab.ram('hasKayak'))
    lab.face('up'); f0 = lab.ram('frameCount', 2); lab.press('A', 2)
    print('  pressed A: box', lab.ram('boxState'), 'frames', lab.ram('frameCount', 2) - f0, 'dir', lab.ram('heroDir'), 'atk', lab.ram('atk'))
check(lab.map == N('Jackson Ward') and lab.ram('tradeItem') == 2, f"the Jackson Ward musician trades sheet music for it (map {lab.map}, trade {lab.ram('tradeItem')}, challenge {lab.ram('chalOn')}, at {lab.pos}, box {lab.ram('boxState')})")
travel(lab, N('Carytown'), close_box)
walk((22, 17))
for k in range(6):   # (a rat in the doorway knocks you back: this checks the trade, not the bot's fighting)
    e = lab.enemy(k)
    if e['alive'] and abs(e['x'] - lab.pos[0]) + abs(e['y'] - lab.pos[1]) < 64: lab.fight(k)
for _ in range(5):   # (or a hit on the doorstep turns you back)
    walk((22, 17)); lab.wait_ready()
    lab.steer_to(22 * 16 + 8, 17 * 16 + 8, 60)   # (in front of the door, not half in front of the wall by it)
    lab.run('UP', 20); lab.run(None, 60); close_box()
    if lab.map == N('The Byrd Theatre'): break
talk_until((10, 3), 'up', lambda: lab.ram('tradeItem') == 3)
check(lab.map == N('The Byrd Theatre') and lab.ram('tradeItem') == 3, 'the Byrd organist trades a river map')
walk((7, 8)); lab.run('DOWN', 30); lab.run(None, 60)
travel(lab, N('Belle Isle'), close_box)
talk_until((8, 5), 'up', lambda: lab.ram('hasKayak') == 1)
check(lab.ram('hasKayak') == 1, 'the Belle Isle kayaker lends a kayak')
travel(lab, N('Manchester'), close_box)
check(lab.map == N('Manchester'), 'paddle across the James to Manchester')
check(song() in ('south', 'night'), f'south of the river, its own theme (or the night theme after dark) ({song()})')
travel(lab, N('Forest Hill Park'), close_box)
for _ in range(3):
    equip(2); walk((22, 9)); lab.face('up'); lab.wait_ready(); lab.press('B', 2); walk((22, 12)); lab.run(None, 90)
    if lab.ram('colRam', 1, False, 8 * 32 + 22) == 1: continue   # (the rubble's still there: another keg)
    walk((22, 8)); lab.run('UP', 20); lab.run(None, 30)
    if lab.ram('hasCarkey'): break
lab.screenshot(f'{out}/23-carillon-key.png'); close_box()
check(lab.map == N('Forest Hill Park') and lab.ram('hasCarkey') == 1, 'a keg clears the Forest Hill rubble: the Carillon Key')
travel(lab, N('Byrd Park & Maymont'), close_box)
walk((4, 8)); lab.run('UP', 20); lab.run(None, 70); close_box()
check(lab.map == lab.map_named('Carillon Base'), 'the key opens the Carillon')
clear_room()
# stage 22b: a block goes every way (up and down never worked)
def push_ways():
    s, r = lab.emu.get_state(), {}
    for d, (dx, dy) in (('RIGHT', (1, 0)), ('LEFT', (-1, 0)), ('UP', (0, -1)), ('DOWN', (0, 1))):
        for k in range(lab.ram('blkN')):
            lab.emu.set_state(s); lab.run(None, 1)
            bx, by = lab.ram('blkTX', 1, False, k), lab.ram('blkTY', 1, False, k)
            if any(lab.ram('colRam', 1, False, (by + q * dy) * 32 + bx + q * dx) for q in (-1, 1)): continue
            for n, v in (('px', (bx - dx) * 16 + 8), ('py', (by - dy) * 16 + 8)):
                lab.poke(n, v & 0xFF, 0); lab.poke(n, v >> 8, 1)
            lab.run(None, 3)
            for _ in range(60):
                for q in range(6): lab.poke('enAlive', 0, q)
                lab.run(d, 1)
            lab.run(None, 10)
            r[d] = (lab.ram('blkTX', 1, False, k) - bx) * dx + (lab.ram('blkTY', 1, False, k) - by) * dy > 0
            break
    lab.emu.set_state(s); lab.run(None, 1)
    return r
_w = push_ways()
check(len(_w) == 4 and all(_w.values()), f'stage 22b: a block can be pushed every way ({_w})')
push((3, 5), 'RIGHT', 320)
lab.screenshot(f'{out}/24-carillon-base.png')
check(lab.ram('roomFlags', 1, False, lab.map) & 16, 'a push block onto the switch opens the gate')
walk((7, 1)); lab.run('UP', 40); lab.run(None, 40); close_box()
check(lab.map == lab.map_named('Rope Room') and clear_room(), 'the Rope Room is cleared')
walk((1, 5)); lab.run('LEFT', 40); lab.run(None, 40); close_box()
clear_room()
push((3, 3), 'RIGHT', 300); push((12, 7), 'LEFT', 300)
lab.screenshot(f'{out}/25-bell-loft.png')
check(lab.map == lab.map_named('Bell Loft') and lab.ram('roomFlags', 1, False, lab.map) & 16, 'two blocks solve the Bell Loft')
walk((12, 5)); lab.face('right'); lab.press('A', 60); close_box()
check(lab.ram('keys', 1, False, lab.ram('roomArea')) == 1, 'a small key')
walk((14, 5)); lab.run('RIGHT', 40); lab.run(None, 40)
walk((7, 1)); lab.run('UP', 10); lab.run('UP', 40); lab.run(None, 60)
check(lab.map == lab.map_named('The Great Bell') and lab.ram('boxState'), 'the key opens the Great Bell')
lab.screenshot(f'{out}/26-the-great-bell.png'); close_box()
shot = False
for _ in range(9000):
    if lab.ram('boxState') or not lab.ram('bossOn') or lab.map != lab.map_named('The Great Bell'):
        break
    if lab.ram('hp') <= 2:
        lab.poke('hp', lab.ram('hpMax'))
    st, bt = lab.ram('bossState'), lab.ram('bossT')
    bx, by = lab.ram('bossX', 2, True) >> 4, lab.ram('bossY', 2, True) >> 4
    x, y = lab.pos
    dx, dy = bx - x, (by - 4) - y
    if st == 2:
        if not shot and lab.ram('bossSt') < 100:
            lab.screenshot(f'{out}/27-bell-slams.png'); shot = True
        if abs(dx) < 12 and abs(dy) < 24:
            lab.run('UP' if dy < 0 else 'DOWN', 1); lab.press('A', 8)
        elif abs(dx) < 22 and abs(dy) < 12:
            lab.run('RIGHT' if dx > 0 else 'LEFT', 1); lab.press('A', 8)
        else:
            lab.run(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) > abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
    elif st == 4 or (st == 0 and bt % 140 > 110):
        gx = 40 if bx > 120 else 200
        b = []
        if abs(gx - x) > 3: b.append('RIGHT' if gx > x else 'LEFT')
        if abs(100 - y) > 3: b.append('DOWN' if 100 > y else 'UP')
        lab.run('+'.join(b) or None, 1)
    else:
        lab.run(None, 1)
check(not lab.ram('bossOn') and lab.ram('roomFlags', 1, False, lab.map) & 2, 'the Bronze Bell is beaten')
lab.run(None, 40); close_box()
hpmax = lab.ram('hpMax')
for c in [(7, 4), (9, 4), (7, 4), (9, 4)]:   # twice round: a pickup text box can cut a walk short
    try:
        lab.walk_to_cell(*c)
    except RuntimeError:
        pass
    lab.run(None, 20); close_box(); lab.run('DOWN', 4); lab.run(None, 20); close_box()
lab.screenshot(f'{out}/28-bell-beaten.png')
colours('after the Bronze Bell')
check(lab.ram('keystones') == 15, 'the Bronze Keystone (4 of 4)')
check(lab.ram('hpMax') == hpmax + 2, 'and a heart container')
walk((7, 9)); lab.run('DOWN', 30); lab.run(None, 60); close_box()
equip(2); walk((14, 5)); lab.face('right'); lab.press('B', 2); walk((10, 5)); lab.run(None, 100)
walk((15, 5)); lab.run('RIGHT', 30); lab.run(None, 60); close_box()
check(lab.map == lab.map_named('Belfry Ledge') and clear_room(), 'a keg opens the Belfry Ledge')
walk((8, 4)); lab.face('up'); lab.press('A', 60)
lab.screenshot(f'{out}/29-heart-piece.png'); close_box()
check(lab.ram('pieces') == 1, 'a heart piece (1 of 4)')
walk((0, 5)); lab.run('LEFT', 30); lab.run(None, 60); close_box()
walk((7, 9)); lab.run('DOWN', 30); lab.run(None, 60); close_box()
walk((7, 9)); lab.run('DOWN', 30); lab.run(None, 60); close_box()
check(lab.map == lab.map_named('Byrd Park & Maymont'), 'back out to Byrd Park')

# Stage 6: the Conservatory at Lewis Ginter, the Watering Can and the Titan Arum.
travel(lab, lab.map_named('Lewis Ginter Botanical Garden'), close_box)
lab.walk_to_cell(8, 6); lab.run('UP', 20); lab.run(None, 70); close_box()
check(lab.map == lab.map_named('Palm House'), 'north to Lewis Ginter and into the Conservatory')
clear_room()
lab.walk_to_cell(14, 5); lab.run('RIGHT', 30); lab.run(None, 60); close_box()
check(lab.map == lab.map_named('Orchid Room') and clear_room(), 'the Orchid Room is cleared')
lab.run(None, 30)
lab.walk_to_cell(4, 3); lab.face('up'); lab.press('A', 60)
lab.screenshot(f'{out}/30-watering-can.png'); close_box()
check(lab.ram('hasCan') == 1 and lab.ram('eqItem') == 6, 'a chest appears with the Watering Can')
lab.walk_to_cell(7, 4); lab.face('right'); lab.press('B', 10); close_box(); lab.run(None, 20)
check(all(lab.ram('colRam', 1, False, 4 * 32 + x) == 0 for x in range(8, 12)), 'the sprout grows a vine across the gap')
lab.walk_to_cell(12, 4); lab.face('up'); lab.press('A', 60); close_box()
lab.screenshot(f'{out}/31-vine-bridge.png')
check(lab.ram('keys', 1, False, lab.ram('roomArea')) == 1, 'over the vine to the key on the island')
lab.walk_to_cell(0, 5); lab.run('LEFT', 30); lab.run(None, 60); close_box()
lab.walk_to_cell(7, 1); lab.run('UP', 40); lab.run(None, 60); close_box()
check(lab.map == lab.map_named('Fern Gully'), 'the key opens Fern Gully')
lab.walk_to_cell(5, 8); lab.face('up'); lab.press('B', 10); close_box(); lab.run(None, 20)
check(clear_room() and lab.ram('roomFlags', 1, False, lab.map) & 16, 'a second vine, and Fern Gully is cleared')
lab.walk_to_cell(12, 3); lab.face('up'); lab.press('A', 60); close_box()
lab.screenshot(f'{out}/32-fern-gully.png')
lab.walk_to_cell(7, 1)
for _f in range(300):   # (the boss's song takes a moment to load: stage 16's has echo and more samples)
    lab.run('UP' if _f < 40 else None, 1)
    if _f > 40 and lab.map == lab.map_named('Under the Dome') and lab.ram('boxState'): break
check(lab.map == lab.map_named('Under the Dome') and lab.ram('boxState'), 'the gate opens Under the Dome')
lab.screenshot(f'{out}/33-titan-arum.png'); close_box()
shot = False
hpmax = lab.ram('hpMax')
for _ in range(60):
    if not lab.ram('bossOn') or lab.map != lab.map_named('Under the Dome'):
        break
    if lab.ram('hp') <= 3:
        lab.poke('hp', lab.ram('hpMax'))
    close_box()
    if lab.ram('bossState') != 2:
        try:
            lab.walk_to_cell(8, 5)
        except RuntimeError:
            pass
        lab.face('up'); lab.press('B', 4)
        if lab.ram('bossState') == 2 and not shot:
            close_box(); lab.run(None, 4); lab.screenshot(f'{out}/34-arum-blooms.png'); shot = True
        close_box()
    else:
        lab.run('UP', 6); lab.press('A', 10)
check(not lab.ram('bossOn') and lab.ram('roomFlags', 1, False, lab.map) & 2, 'watered, the Titan Arum blooms and is beaten')
lab.run(None, 30); close_box()
try:
    lab.walk_to_cell(9, 5)
except RuntimeError:
    pass
lab.run(None, 20); close_box(); lab.run('DOWN', 4); lab.run(None, 20); close_box()
check(lab.ram('hpMax') == hpmax + 2, 'and a heart container')
lab.screenshot(f'{out}/35-arum-beaten.png')
colours('after the Titan Arum')
lab.walk_to_cell(7, 7); lab.run('DOWN', 30); lab.run(None, 60); close_box()
check(lab.map == lab.map_named('Lewis Ginter Botanical Garden'), 'the stairs lead back out to Lewis Ginter')

# Stage 6: gear from around town, and the item menu on START.
def walk(cell):
    m0, outdoor = lab.map, lab.ram('mapW') == 32
    for _ in range(4):
        try:
            lab.walk_to_cell(*cell)
        except RuntimeError:
            close_box(); lab.run(None, 30)
        if lab.map != m0 and not outdoor:
            return          # walked out a door on purpose
        if lab.map != m0:   # knocked over an edge: come back
            close_box(); travel(lab, m0, close_box)
            continue
        if (lab.pos[0] // 16, lab.pos[1] // 16) == tuple(cell):
            return
    lab.walk_to_cell(*cell)
def talk2(cell, d):
    walk(cell); lab.face(d); lab.press('A', 60); close_box()
def open_start():
    for _ in range(4):   # (a hit in between knocks the hero back, and START waits for that)
        lab.wait_ready()
        lab.press('START', 10)
        if lab.ram('boxState') == 5: return True
    return False
def menu_pick(item):
    if not open_start(): return False
    items = [lab.ram('menuList', 1, False, i) for i in range(lab.ram('menuN'))]
    if item not in items: return False
    for _ in range(40):
        if lab.ram('menuCur') == items.index(item): break
        lab.press('DOWN' if lab.ram('menuCur') < items.index(item) else 'UP', 4)
    lab.press('A', 6)
    return lab.ram('eqItem') == item and not lab.ram('boxState')
N = lab.map_named
travel(lab, N("Scott's Addition"), close_box)
for _ in range(4):
    talk2((13, 9), 'up')
    if lab.ram('hasBalls'): break
check(lab.ram('hasBalls') and lab.ram('balls') == 15, 'the Ballplayer in Scott\'s Addition gives you Baseballs')
walk((23, 5)); lab.run('UP', 20); lab.run(None, 60); close_box()
lab.poke('hp', 2)
talk2((7, 4), 'up')
check(lab.map == N("Scott's Addition Taproom") and lab.ram('hasBottle') and lab.ram('bottleFull') and lab.ram('hp') == lab.ram('hpMax'),
      'the Brewer pours a bottle of Ginger Beer and tops up your hearts')
walk((7, 9)); lab.run('DOWN', 30); lab.run(None, 60); close_box()
for _ in range(5):                       # (not while a rat has just knocked you back)
    lab.press('START', 10)
    if lab.ram('boxState') == 5: break
    close_box(); lab.run(None, 40)
lab.screenshot(f'{out}/36-item-menu.png')
check(lab.ram('boxState') == 5 and lab.ram('menuN') >= 7, f"START opens the item menu ({lab.ram('menuN')} items)")
lab.press('START', 6)
check(menu_pick(7), 'the menu puts Baseballs on B')
b0 = lab.ram('balls'); lab.face('down')
for _ in range(4):
    close_box(); lab.run(None, 20); lab.press('B', 4)
    if lab.ram('balls') < b0: break
lab.screenshot(f'{out}/37-baseball.png')
check(lab.ram('balls') == b0 - 1, f"B throws a baseball ({b0} -> {lab.ram('balls')}, box {lab.ram('boxState')})")
travel(lab, N('Byrd Park & Maymont'), close_box)
try:
    lab.walk_to_cell(12, 17)
except RuntimeError:
    pass
lab.run(None, 20); close_box()
check(lab.ram('hasBib'), 'a race bib in Byrd Park')
travel(lab, N('The Fan'), close_box)
for _ in range(4):
    talk2((26, 7), 'up')
    if lab.ram('hasShoes'): break
check(lab.ram('hasShoes'), 'the Runner in the Fan trades his spare Running Shoes for it')
check(menu_pick(8), 'Running Shoes on B')
walk((10, 12)); lab.face('right'); x0 = lab.pos[0]; lab.press('B', 1); lab.run(None, 8)
lab.screenshot(f'{out}/38-dash.png'); lab.run(None, 20)
check(lab.pos[0] - x0 > 40, f'B dashes ({lab.pos[0] - x0} px)')
travel(lab, N('Rocketts Landing'), close_box)
_st = lab.emu.get_state()
lab.run(None, 30)
_e = lab.stream_walk()
check(lab.map == N('Rocketts Landing') and _e == (0, 0, 0), f"stage 16: walking Rocketts Landing, the streamed map's slot counts, words and tiles stay right (wrong: {_e})")
for _bike in (False, True):
    lab.emu.set_state(_st)
    lab.run(None, 30)
    _b, _lag, _n = lab.stream_run((('DOWN', 60), ('UP', 120), ('DOWN', 60), ('RIGHT', 60), ('DOWN', 40), ('UP', 40)), _bike)
    check(_n > 100 and _b == 0 and _lag <= 48, f"stage 16: up and down fast {'on the bike' if _bike else 'on foot'}, every frame's map is right and the camera keeps up ({_b} of {_n} frames wrong, {_lag} px behind)")
lab.emu.set_state(_st)
lab.run(None, 1)
for _ in range(4):
    talk2((20, 11), 'up')
    if lab.ram('hasBike'): break
check(lab.ram('hasBike'), 'the Trail Cyclist at Rocketts Landing hands over a bicycle')
walk((6, 12))
for k in range(6): lab.poke('enAlive', 0, k)   # (a crab in the way bumps you back, or off B)
lab.wait_ready()
lab.press('B', 2)
moved = frames = 0
for _ in range(60):
    x0 = lab.pos[0]; lab.run('RIGHT', 1)
    if lab.pos[0] != x0: moved += lab.pos[0] - x0; frames += 1
lab.screenshot(f'{out}/39-bike.png')
check(lab.ram('riding') and frames and moved / frames >= 1.9, f'B hops on the bike: {moved / max(frames, 1):.2f} px a frame (walking is 1.5)')
for _ in range(3):
    lab.press('A', 4); close_box()
    if not lab.ram('riding'): break
check(not lab.ram('riding'), 'A hops off')
check(menu_pick(10), 'Ginger Beer on B')
lab.poke('hp', 1); lab.press('B', 10); close_box()
check(lab.ram('hp') == lab.ram('hpMax') and not lab.ram('bottleFull'), 'drinking it refills every heart')
travel(lab, N('Carytown'), close_box)
walk((6, 17)); lab.run('UP', 30); lab.run(None, 40)
lab.poke('coins', 200); lab.poke('balls', 5)
walk((8, 5)); lab.face('up'); lab.press('A', 10)
k0 = lab.ram('powder')
for idx, what in ((9, 'Ginger Beer'), (10, '10 Baseballs'), (7, 'Big Satchel'), (11, '4 Powder Kegs'), (11, '4 Powder Kegs')):
    while lab.ram('shopCur') < idx: lab.press('DOWN', 3)
    while lab.ram('shopCur') > idx: lab.press('UP', 3)
    if idx == 10: lab.screenshot(f'{out}/40-shop-gear.png')
    lab.press('A', 60); lab.press('A', 10)
lab.press('B', 10)
check(lab.ram('bottleFull') and lab.ram('balls') == 15 and lab.ram('capBalls') == 50 and lab.ram('capPowder') == 16,
      'Carytown Goods refills the bottle, sells baseballs and the Big Satchel')
check(lab.ram('powder') == min(16, k0 + 8), f"and powder kegs ({k0} -> {lab.ram('powder')})")
walk((7, 8)); lab.run('DOWN', 30); lab.run(None, 60); close_box()
check(lab.map == N('Carytown'), 'back out to Carytown')

# Stage 6: the finale. The four keystones open the Church Hill Tunnel; the Richmond Vampire; the ending.
def equip(item):
    lab.wait_ready()   # (a map or its song may still be loading)
    for _ in range(12):
        if lab.ram('eqItem') == item: return True
        lab.press('SELECT', 2)
    return lab.ram('eqItem') == item
travel(lab, N('Church Hill'), close_box)
lab.run('RIGHT', 20)   # off the edge, then deal with whatever's waiting by it
for _ in range(4):
    near = [k for k in range(6) if lab.enemy(k)['alive'] and abs(lab.enemy(k)['x'] - lab.pos[0]) + abs(lab.enemy(k)['y'] - lab.pos[1]) < 96]
    if not near or lab.map != N('Church Hill'): break
    lab.fight(near[0], 300)
if lab.map != N('Church Hill'): travel(lab, N('Church Hill'), close_box); lab.run('RIGHT', 20)
walk((4, 5)); lab.steer_to(72, 90); lab.run('UP', 40); lab.run(None, 70); close_box()
check(lab.map == N('Church Hill Tunnel'), 'the four keystones open the Church Hill Tunnel')
lab.screenshot(f'{out}/41-church-hill-tunnel.png')
clear_room()
entry_clear = clear_room()
for _ in range(3):
    if lab.ram('colRam', 1, False, 5 * 32 + 15) == 0: break
    equip(2); walk((14, 5)); lab.face('right'); lab.press('B', 2); walk((10, 5)); lab.run(None, 100)
wall = [lab.ram('colRam', 1, False, y * 32 + 15) for y in (4, 5, 6)]
walk((15, 5)); lab.run('RIGHT', 30); lab.run(None, 60); close_box()
in_siding = lab.map == N('Flooded Siding')
siding_clear = in_siding and clear_room()
check(in_siding and siding_clear, f"a keg opens the Flooded Siding (entry cleared {entry_clear}, wall {wall}, map {lab.map}, powder {lab.ram('powder')}, "
      f"left {[(lab.enemy(k)['type'], lab.enemy(k)['x'], lab.enemy(k)['y']) for k in range(6) if lab.enemy(k)['alive']]})")
equip(5); walk((7, 5)); lab.face('right'); lab.press('B', 8); lab.run(None, 60); close_box()
check(lab.ram('keys', 1, False, lab.ram('roomArea')) == 1, 'the Gold-Bug fetches the key from the island')
walk((7, 1)); lab.run('UP', 10); lab.run('UP', 40); lab.run(None, 60); close_box()
check(lab.map == N('Signal Room') and clear_room(), 'the key opens the Signal Room')
equip(3)
for cx, cy, d in [(3, 3, 'up'), (12, 3, 'up'), (3, 7, 'down'), (12, 7, 'down')]:
    walk((cx, cy)); lab.face(d); lab.press('B', 4)
lab.run(None, 20)
check(lab.ram('roomFlags', 1, False, lab.map) & 16, 'four signal lamps lit')
lab.screenshot(f'{out}/42-signal-room.png')
walk((0, 5)); lab.run('LEFT', 30); lab.run(None, 70)
check(lab.map == N('Engine 231') and lab.ram('boxState'), 'the gate opens on Engine 231')
close_box()
shot = set()
for _ in range(20000):
    if not lab.ram('bossOn') or lab.map != N('Engine 231'):
        break
    if lab.ram('boxState'):
        close_box(); continue
    if lab.ram('hp') <= 4:
        lab.poke('hp', lab.ram('hpMax'))
    bats = [k for k in range(6) if lab.enemy(k)['alive']]
    if lab.ram('vampSwarm') or (lab.ram('vampGone') and bats):
        if 'swarm' not in shot and lab.ram('vampSwarm'):
            lab.screenshot(f'{out}/44-swarm.png'); shot.add('swarm')
        if bats:
            x, y = lab.pos
            lab.fight(min(bats, key=lambda k: abs(lab.enemy(k)['x'] - x) + abs(lab.enemy(k)['y'] - y)), 200)
        else:
            lab.run(None, 1)
        continue
    if lab.ram('vampGone'):
        lab.run(None, 1); continue
    bx, by = lab.ram('bossX', 2, True) >> 4, lab.ram('bossY', 2, True) >> 4
    x, y = lab.pos
    dx, dy = bx - x, (by - 4) - y
    if 'vamp' not in shot and abs(dx) < 50 and abs(dy) < 50:
        lab.screenshot(f'{out}/43-richmond-vampire.png'); shot.add('vamp')
    if abs(dx) < 12 and abs(dy) < 20:
        lab.run('UP' if dy < 0 else 'DOWN', 1); lab.press('A', 8)
    elif abs(dx) < 20 and abs(dy) < 12:
        lab.run('RIGHT' if dx > 0 else 'LEFT', 1); lab.press('A', 8)
    else:
        lab.run_safe(('RIGHT' if dx > 0 else 'LEFT') if abs(dx) > abs(dy) else ('DOWN' if dy > 0 else 'UP'), 1)
check(not lab.ram('bossOn') and lab.ram('gameWon'), 'the Richmond Vampire is beaten')
lab.run(None, 60)
lab.screenshot(f'{out}/45-the-fog-lifts.png')
colours('after the Vampire')
lab.data.update_ram()
sb = bytes(lab.data.memory.blocks[0x7E0000][lab.sym['saveBuf'] - 0x7E0000:][:400])
check(b'Ada and the Fog' in sb.replace(b'\n', b' '), "the archivist's story is named for the hero (Ada and the Fog)")
for _ in range(60):
    if not lab.ram('boxState'): break
    lab.press('A', 8)
lab.run(None, 200)
lab.screenshot(f'{out}/46-lamps-come-back-on.png')
for t in range(200):
    lab.run(None, 20)
    if t == 60:
        lab.screenshot(f'{out}/47-credits.png')
        check(song() == 'win', f'the credits roll to the victory theme ({song()})')
    if lab.map == N('Church Hill') and t > 40: break
lab.run(None, 30)
check(lab.map == N('Church Hill') and lab.pos == (72, 72), 'the lamps come back on, the credits roll, and you are back on Church Hill')
check(song() == 'town', f'and the town theme again ({song()})')

# Stage 3: let an enemy take the last half-heart; wake in Capitol Square.
lab.poke('hp', 1)
# put a rat right on top of the hero (wherever the gear run ended, there may be none nearby)
lab.poke('enAlive', 1, 0); lab.poke('enType', 0, 0); lab.poke('enHp', 1, 0); lab.poke('enFlash', 0, 0)
for _ in range(300):
    if lab.ram('dying'):
        break
    x, y = lab.pos
    for name, v in (('enX', x * 16), ('enY', y * 16)):
        lab.poke(name, v & 0xFF, 0); lab.poke(name, (v >> 8) & 0xFF, 1)
    lab.run(None, 1)
check(lab.ram('dying') == 1, 'an enemy takes the last heart')
lab.run(None, 60)
lab.screenshot(f'{out}/22-fog-takes-you.png')
for _ in range(10):
    if not lab.ram('boxState'):
        break
    lab.press('A', 6)
lab.run(None, 60)
check(lab.map == 12 and lab.pos == (120, 136), f'wakes by the fountain in Capitol Square (map {lab.map}, {lab.pos})')
check(lab.ram('hp') == lab.ram('hpMax'), 'with full hearts')

# Stage 8: night, weather and dark rooms (last, so poking the clock and the sky can't change the run above).
def set_clock(v):
    lab.poke('dayClock', v & 0xFF, 0); lab.poke('dayClock', v >> 8, 1)
def brightness():
    return float(screen()[24:].mean())
lab.poke('wx', 0); lab.poke('wxK', 0); lab.poke('wxNext', 255)
set_clock(4500); lab.run(None, 4); day = brightness()
set_clock(16 * 1500); lab.run(None, 4); night = brightness()
lab.screenshot(f'{out}/48-night.png')
check(lab.ram('darkLevel') == 4 and night < day * .9, f'night falls at 10pm ({day:.0f} -> {night:.0f} brightness)')
check(lab.ram('lightR1') == (108 if lab.ram('hasLantern') else 64), f"a circle of light around you, wider with the lantern ({lab.ram('lightR1')})")
set_clock(12 * 1500 + 600); lab.run(None, 4)
check(0 < lab.ram('darkLevel') < 4, f"dusk comes on gradually (level {lab.ram('darkLevel')})")
set_clock(4500); lab.run(None, 4)
lab.poke('wx', 1); lab.poke('wxK', 255); lab.run(None, 30)
lab.screenshot(f'{out}/49-rain.png')
check(lab.ram('oamShown', 1, False, 100) == 1 and brightness() < day, 'rain falls and the sky darkens')
lab.poke('boltT', 120)                   # lightning, a long way off: one slow glow
_br = []
for _ in range(90):
    _br.append(brightness()); lab.run(None, 1)
_top = _br.index(max(_br))
check(_br[_top] > _br[0] + 10 and abs(_br[-1] - _br[0]) < 6 and max(abs(b - a) for a, b in zip(_br, _br[1:])) < 12
      and all(b > a - 3 for a, b in zip(_br[:_top], _br[1:_top + 1])) and all(b < a + 3 for a, b in zip(_br[_top:], _br[_top + 1:])),
      f'stage 24: lightning is one slow glow, up and then down ({_br[0]:.0f} to {_br[_top]:.0f} and back to {_br[-1]:.0f})')
lab.run(None, 60)
lab.poke('wx', 3); lab.run(None, 30)
lab.screenshot(f'{out}/50-snow.png')
check(lab.ram('oamShown', 1, False, 100) == 1 and brightness() > day, 'snow falls and washes the sky out')
lab.poke('wx', 0); lab.poke('wxK', 0); lab.run(None, 4)
travel(lab, N('Hollywood Cemetery'), close_box)
check(song() in ('grave', 'night'), f'stage 24: Hollywood Cemetery has music of its own ({song()})')
walk((28, 17)); lab.run('UP', 30); lab.run(None, 60); close_box()
for _w in range(300):
    if lab.ram('lightR1'): break
    lab.run(None, 1)
lab.screenshot(f'{out}/51-dark-room.png')
check(lab.ram('darkLevel') == 4 and lab.ram('lightR1') == (120 if lab.ram('hasLantern') else 76),
      f"the Foundry Gate is dark but for your light (map {lab.map}, radius {lab.ram('lightR1')})")

# Stage 9: town life. Cars and the bus, townspeople out for a walk, pigeons, the bateau.
def poke16k(name, k, v):
    lab.poke(name, v & 0xFF, 2 * k); lab.poke(name, (v >> 8) & 0xFF, 2 * k + 1)
set_clock(4500)
for _ in range(3):   # back out of the Foundry Gate the way we came
    if lab.map == N('Hollywood Cemetery'): break
    lab.run('DOWN', 40); lab.run(None, 40); close_box()
travel(lab, N('Broad Street'), close_box)
lab.run(None, 10)
cars = [(lab.ram('carOn', 1, False, k), lab.ram('carBus', 1, False, k)) for k in range(2)]
check(cars == [(1, 1), (1, 0)], f'Broad Street has the Pulse bus and a car ({cars})')
x0 = lab.ram('carX', 2, True, 1)
lab.run(None, 30)
check(lab.ram('carX', 2, True, 1) != x0, 'the car drives along')
# wait for the bus to come onto the screen, then take a picture (from the pavement by its lane: the view is 7 cells tall)
g = lab.solid_grid()
ly = lab.ram('carY', 2, True, 0) // 16
spot = min(((cx, cy) for cy in range(ly + 1, min(22, ly + 4)) for cx in range(2, 30) if not g[cy][cx]),
           key=lambda c: abs(c[0] - lab.pos[0] // 16) + 3 * (c[1] - ly))
walk(spot)
for _ in range(600):
    bx = lab.ram('carX', 2, True, 0) >> 4
    if lab.ram('camX', 2, True) + 20 < bx < lab.ram('camX', 2, True) + 100:   # (the screen is 128 map pixels wide)
        break
    lab.run(None, 1)
lab.screenshot(f'{out}/52-broad-street-bus.png')
check(any(lab.ram('oamShown', 1, False, 40 + i) == 2 for i in range(20)), 'the bus is drawn')
# step into the car's lane just ahead of it: it stops for you and waits
cx, cy = lab.ram('carX', 2, True, 1) >> 4, lab.ram('carY', 2, True, 1)
lab.poke('inv', 255)
d = -1 if lab.ram('carDir', 1, False, 1) >= 128 else 1
if not 40 < cx + d * 24 < 470:   # (too near the edge to get ahead of it: wait till it's further along)
    for _ in range(400):
        lab.run(None, 1); cx = lab.ram('carX', 2, True, 1) >> 4
        if 60 < cx < 450: break
    cy = lab.ram('carY', 2, True, 1)
poke16('px', cx + d * 24); poke16('py', cy)
lab.run(None, 30)
close_box(); lab.run(None, 30)   # (one of the paintings may be lying there: its text stops the cars too)
xs = lab.ram('carX', 2, True, 1); lab.run(None, 60)
check(lab.ram('carStop', 1, False, 1) == 1 and lab.ram('carX', 2, True, 1) == xs, 'a car stops for you')
lab.screenshot(f'{out}/53-car-stops.png')
lab.run('RIGHT', 30)
edge = (lab.ram('carX', 2, True, 1) >> 4) - 13
check(lab.pos[0] < edge, f"and you can't walk through it (you {lab.pos[0]}, its back bumper {edge})")
close_box()   # (a painting picked up on the way: its text stops everything)
lab.run('DOWN', 30)
for i in range(12):
    close_box()
    if lab.ram('carX', 2, True, 1) != xs: break
    lab.run('UP' if i >= 4 else 'DOWN', 12); lab.run(None, 20)   # out of its lane, whichever way is open
check(lab.ram('carX', 2, True, 1) != xs, 'it drives on once you are out of the way')
# the Local on Broad Street wanders near home
k = 1
home = (lab.ram('npcHx', 2, True, k), lab.ram('npcHy', 2, True, k))
moved = False
for _ in range(40):
    lab.run(None, 30)
    p_ = (lab.ram('npcX', 2, True, k), lab.ram('npcY', 2, True, k))
    moved |= p_ != home
    if abs(p_[0] - home[0]) >= 40 or abs(p_[1] - home[1]) >= 40: moved = None; break
check(moved is True, f'a townsperson walks about, staying near home ({home} -> {p_})')
# pigeons take off when you come close
if lab.ram('birdSt', 1, False, 0) != 0:   # we startled it on the way here: put it back on its perch
    for nm, hm in (('birdX', 'birdHx'), ('birdY', 'birdHy')):
        v = lab.ram(hm, 2, False, 0); lab.poke(nm, v & 0xFF, 0); lab.poke(nm, v >> 8, 1)
    lab.poke('birdSt', 0)
bird = (lab.ram('birdX', 2, True, 0) >> 4, lab.ram('birdY', 2, True, 0) >> 4)
check(lab.ram('birdSt', 1, False, 0) == 0, f'a pigeon sits on Broad Street {bird}')
walk((bird[0] // 16, bird[1] // 16 - 2))
lab.steer_to(bird[0], lab.pos[1], 60)   # (straight above it, not half behind what's beside it)
for _ in range(30):
    if lab.ram('birdSt', 1, False, 0): break
    lab.run('DOWN', 2)
lab.run(None, 12)
lab.screenshot(f'{out}/54-pigeon.png')
check(lab.ram('birdSt', 1, False, 0) in (1, 2), f"and flies off as you come near (state {lab.ram('birdSt', 1, False, 0)})")
# the bateau: three parts for the river historian at Ancarrow's Landing
def take_pickup(kind):
    for k in range(6):
        if lab.ram('pkKind', 1, False, k) == kind:
            back = lab.pos   # the sandbar is out in the water: hop over and back
            poke16('px', lab.ram('pkX', 2, True, k)); poke16('py', lab.ram('pkY', 2, True, k))
            lab.run(None, 10)
            poke16('px', back[0]); poke16('py', back[1])
            return True
    return False
travel(lab, N('Pony Pasture'), close_box)
lab.run(None, 10)
got = take_pickup(14)
check(got and lab.ram('parts') == 1 and lab.ram('boxState'), f"a bateau part at Pony Pasture ({lab.ram('parts')} of 3)")
lab.screenshot(f'{out}/55-bateau-oar.png')
close_box(); take_pickup(14); close_box()
check(lab.ram('parts') == 2, 'and another')
travel(lab, N("Ancarrow's Landing"), close_box)
lab.run(None, 10)
take_pickup(14); close_box()
check(lab.ram('parts') == 3, 'the third on the island off the landing')
coins, hpm = lab.ram('coins', 2), lab.ram('hpMax')
for _ in range(4):
    walk((16, 12)); lab.face('up'); lab.press('A', 40)
    if lab.ram('bateauDone'): break
    close_box()
lab.screenshot(f'{out}/56-the-bateau.png')
close_box()
check(lab.ram('bateauDone') and lab.ram('coins', 2) == min(999, coins + 50) and lab.ram('hpMax') == min(20, hpm + 2),
      f"the river historian rebuilds the bateau: 50 coins and a heart charm ({coins} -> {lab.ram('coins', 2)}, {hpm} -> {lab.ram('hpMax')}; map {lab.map} {lab.pos})")

# Stage 10: the neighbourhood challenges.
import re
hdr = open(os.path.join(root, 'maps.h')).read()
def carr(name):
    return [int(v) for v in re.search(r'%s\[\d+\] = \{([^}]*)\}' % name, hdr).group(1).split(',')]
CH = ['flies', 'bus', 'taps', 'lamps', 'melons', 'tenk', 'quiz', 'rats', 'lures', 'ghosts', 'cleanup', 'crabs', 'trolley', 'murals']
chal_off, chal_xy = carr('chalOff'), carr('chalXY')
def chal_cells(c):
    return [(chal_xy[2 * i], chal_xy[2 * i + 1]) for i in range(chal_off[c], chal_off[c + 1])]
def talk_to(k):
    """Walk up to person k on this map and press A (from below, else the other sides)."""
    for _ in range(4):
        nx, ny = lab.ram('npcX', 2, True, k) // 16, lab.ram('npcY', 2, True, k) // 16
        g = lab.solid_grid()
        for (cx, cy), d in (((nx, ny + 1), 'up'), ((nx - 1, ny), 'right'), ((nx + 1, ny), 'left'), ((nx, ny - 1), 'down')):
            if 0 <= cx < 32 and 0 <= cy < 22 and not g[cy][cx]:
                walk((cx, cy)); lab.face(d); lab.press('A', 30)
                if lab.ram('boxState'): return True
                break
        lab.run(None, 30)
    return False
def accept(k, want=None):
    """Talk to them until they offer their challenge (or minigame: want=3), then say yes."""
    for _ in range(4):
        r = talk_to(k)
        if os.environ.get('DEBUG'):
            print('  accept', k, 'map', lab.map, 'talked', r, 'box', lab.ram('boxState'), 'ask', lab.ram('askKind'), 'at', lab.pos, 'dir', lab.ram('heroDir'),
                  'npc', (lab.ram('npcX', 2, True, k), lab.ram('npcY', 2, True, k)))
        for _ in range(30):
            if lab.ram('boxState') in (0, 6): break
            lab.press('A', 6)
        if lab.ram('boxState') == 6 and want and lab.ram('askKind') != want:
            lab.press('B', 10); close_box(); continue   # someone else's question (the person next to them)
        if lab.ram('boxState') == 6:
            for _ in range(3):
                if not lab.ram('askCur'): break
                lab.press('UP', 4)
            lab.press('A', 10)
            return True
        close_box()
    return False
def poke16(name, v, k=0):
    lab.poke(name, v & 0xFF, 2 * k); lab.poke(name, (v >> 8) & 0xFF, 2 * k + 1)
def hop(x, y):
    back = lab.pos
    poke16('px', x); poke16('py', y); lab.run(None, 6)
    poke16('px', back[0]); poke16('py', back[1]); lab.run(None, 2)
lab.poke('inv', 0)
set_clock(4500)
# Melon Roundup in Carytown: eight melons
travel(lab, N('Carytown'), close_box)
lab.run(None, 4)
# (the screen shows 8x7 cells now: go and stand near the Melon Vendor first)
nx, ny = lab.ram('npcX', 2, True, 2) // 16, lab.ram('npcY', 2, True, 2) // 16
g = lab.solid_grid()
near = [(cx, cy) for cy in range(ny - 2, ny + 3) for cx in range(nx - 2, nx + 3)
        if 0 <= cx < 32 and 0 <= cy < 22 and not g[cy][cx] and (cx, cy) != (nx, ny)]
walk(min(near, key=lambda c: abs(c[0] - nx) + abs(c[1] - ny) + (0 if c[1] > ny else 2)))
seen = False
for _ in range(40):
    seen |= lab.ram('oamShown', 1, False, 127) == 2
    lab.run(None, 1)
check(seen, 'a "!" over someone with a challenge')
coins = lab.ram('coins', 2)
check(accept(2) and lab.ram('chalOn') == CH.index('melons') + 1, f"the Melon Vendor's challenge starts (chalOn {lab.ram('chalOn')})")
close_box()
lab.run(None, 30)
lab.screenshot(f'{out}/57-melon-roundup.png')
toks = [(lab.ram('pkX', 2, True, k), lab.ram('pkY', 2, True, k)) for k in range(10) if lab.ram('pkKind', 1, False, k) == 15]
check(len(toks) == len(chal_cells(CH.index('melons'))) and lab.ram('chalNeed') == len(toks), f'melons all over Cary Street ({len(toks)})')
check(lab.ram('oamShown', 1, False, 120) == 1, 'a countdown at the top of the screen')
for x, y in toks:
    hop(x, y)
    if lab.ram('boxState'): break
lab.run(None, 40); lab.screenshot(f'{out}/58-city-pin.png')
check(not lab.ram('chalOn') and lab.ram('pins', 2) & (1 << CH.index('melons')) and lab.ram('coins', 2) == min(999, coins + 25),
      f"gather them all: a city pin and 25 coins ({coins} -> {lab.ram('coins', 2)})")
close_box()
# Catch the Bus on Broad Street: take too long and it's over
travel(lab, N('Broad Street'), close_box)
lab.run(None, 4)
check(accept(0) and lab.ram('chalOn') == CH.index('bus') + 1, 'the Commuter dares you to beat the bus')
close_box()
for _ in range(1500):   # 8 seconds of game time (a busy street runs a little slow)
    if lab.ram('boxState'): break
    lab.run(None, 1)
lab.screenshot(f'{out}/59-times-up.png')
check(not lab.ram('chalOn') and lab.ram('boxState') and not any(lab.ram('pkKind', 1, False, k) == 16 for k in range(10)), "time's up, the flag goes away")
close_box()
accept(0); close_box()
fl = [k for k in range(10) if lab.ram('pkKind', 1, False, k) == 16]
check(len(fl) == 1, 'second try: the flag at the bus shelter')
if fl: hop(lab.ram('pkX', 2, True, fl[0]), lab.ram('pkY', 2, True, fl[0]))
check(lab.ram('pins', 2) & (1 << CH.index('bus')), 'reach it in time: another pin')
close_box()
# Market Rats in Shockoe Bottom: eight rats, six at a time
travel(lab, N('Shockoe Bottom'), close_box)
lab.run(None, 4)
accept(1); close_box()
c = CH.index('rats')
spawned = sum(lab.ram('enChal', 1, False, k) for k in range(6))
check(lab.ram('chalOn') == c + 1 and spawned >= 2, f'Market Rats: rats come out ({spawned} at once, more as you beat them)')
lab.poke('inv', 255)
for _ in range(160):
    if not lab.ram('chalOn'): break
    poke16('chalT', 3000)
    left = [k for k in range(6) if lab.ram('enChal', 1, False, k) and lab.ram('enAlive', 1, False, k)]
    if not left: lab.run(None, 10); continue
    lab.poke('enHp', 1, left[0])
    lab.fight(left[0], 100)   # (short: the clock is only topped up between fights)
    if lab.ram('boxState') and lab.ram('chalOn'):   # (a swing next to the grocer opens his stall: B out of it, and away)
        for _ in range(40):
            if not lab.ram('boxState'): break
            lab.press('B', 6)
        lab.run_safe('DOWN' if lab.pos[1] < 200 else 'UP', 24)
check(lab.ram('pins', 2) & (1 << c), f"clear out eight: a pin ({lab.ram('chalGot')} of {lab.ram('chalNeed')})")
close_box()
lab.poke('inv', 0)
# Light the Gas Lamps on Church Hill with the lantern
travel(lab, N('Church Hill'), close_box)
lab.run(None, 4)
c = CH.index('lamps')
accept(1); close_box()
check(lab.ram('chalOn') == c + 1, 'the Lamplighter hands you the job')
equip(3)
g = lab.solid_grid()
for tx, ty in chal_cells(c):
    for (cx, cy), d in (((tx, ty + 1), 'up'), ((tx, ty - 1), 'down'), ((tx - 1, ty), 'right'), ((tx + 1, ty), 'left')):
        if 0 <= cy < 22 and 0 <= cx < 32 and not g[cy][cx]:
            poke16('px', cx * 16 + 8); poke16('py', cy * 16 + 8); lab.run(None, 2)
            got = lab.ram('chalGot')
            for _ in range(3):   # (a press can land while the hero is still turning)
                lab.face(d); lab.press('B', 6)
                if lab.ram('chalGot') != got or not lab.ram('chalOn'): break
                lab.run(None, 10)
            break
    poke16('chalT', 3000)
    if not lab.ram('chalOn'): break
lab.run(None, 40); lab.screenshot(f'{out}/60-gas-lamps.png')
check(lab.ram('pins', 2) & (1 << c), f"every lamp lit: a pin ({lab.ram('chalGot')} of {lab.ram('chalNeed')})")
close_box()
# The history quiz in Capitol Square: three stories from your journal
travel(lab, N('Capitol Square'), close_box)
lab.run(None, 4)
n_read = sum(bin(lab.ram('loreRead', 1, False, i)).count('1') for i in range(9))
check(n_read >= 1, f'markers read along the way go in the journal ({n_read} so far)')
accept(1)
check(lab.ram('boxState') and lab.ram('askKind') == 0, 'the Tour Guide wants three stories first')
close_box()
for i in range(9): lab.poke('loreRead', 0xFF, i)   # (as if you'd read every marker in town)
accept(1)
allbut = ((1 << len(CH)) - 1) & ~(1 << CH.index('quiz'))   # every other pin, to see the gold paddle
lab.poke('pins', allbut & 0xFF, 0); lab.poke('pins', allbut >> 8, 1)
for q in range(3):
    for _ in range(40):
        if lab.ram('boxState') == 6: break
        lab.press('A', 6)
    if lab.ram('boxState') != 6: break
    if q == 0: lab.screenshot(f'{out}/61-quiz.png')
    for _ in range(3):
        if lab.ram('askCur') >= lab.ram('quizAns'): break
        lab.press('DOWN', 4)
    lab.press('A', 10)
lab.run(None, 20)
lab.screenshot(f'{out}/62-gold-paddle.png')
check(lab.ram('pins', 2) == (1 << len(CH)) - 1 and lab.ram('goldPaddle'), 'three right answers: the last pin, and the paddle turns gold')
close_box()

# Stage 10, part 2: minigames.
def play_mini(k, step, limit=4000):
    """Accept person k's minigame and run step() each frame until it's over; True if it started."""
    if not accept(k, 3): return False
    for _ in range(30):
        if lab.ram('mgKind') and lab.ram('miniOn'): break
        lab.run(None, 1)
    if not lab.ram('miniOn'): return False
    for f in range(limit):
        if not lab.ram('miniOn'): break
        if f == 120:   # (it has loaded and faded in)
            g = lab.ram('mgKind')
            obj, bg = lab.colour_errors(f'race{g - 4}' if 4 <= g <= 6 else f'mini{g - 1}')
            check(not obj and not bg, f"stage 22c: minigame {g}'s colours are right ({obj} of the sprites', {bg} of the picture's wrong)")
        step(f)
    for w in range(300):   # (back to the street: a map load, then the result)
        if w >= 70 and lab.ram('boxState'): break
        lab.run(None, 1)
    return True
# Batting practice: the Ballplayer, now that his pin is won. Swing on time.
travel(lab, N("Scott's Addition"), close_box)
coins = lab.ram('coins', 2)
shot = set()
def bat(f):
    if lab.ram('mgBallOn') and not lab.ram('mgRes') and lab.ram('mgAge') + 1 == lab.ram('mgArr'):
        lab.press('A', 1)
        if 'swing' not in shot: lab.run(None, 6); lab.screenshot(f'{out}/63-batting.png'); shot.add('swing')
    else: lab.run(None, 1)
check(play_mini(1, bat) and lab.ram('mgKind') == 1, 'the Ballplayer pitches: batting practice')
check(lab.ram('mgHits') == 10 and lab.ram('mgHr') == 10, f"swing on time: {lab.ram('mgHits')} hits, {lab.ram('mgHr')} home runs")
check(lab.map == N("Scott's Addition") and lab.ram('boxState') and min(999, coins + 70) <= lab.ram('coins', 2) <= min(999, coins + 75) and lab.ram('miniBest', 2, False, 1) == 20,
      f"back on the street, 70 coins richer ({coins} -> {lab.ram('coins', 2)})")
lab.screenshot(f'{out}/64-batting-result.png')
close_box()
# Tennis at the Ashe Center: follow the ball, swing as it arrives; then let three go by.
travel(lab, N('Arthur Ashe Boulevard'), close_box)
coins = lab.ram('coins', 2)
def tennis(f):
    global coins
    if not f: coins = lab.ram('coins', 2)   # (not before: a coin can turn up on the way to the coach)
    if lab.ram('mgRet') >= 5 or not lab.ram('mgBallOn') or lab.ram('mgBallUp'):
        lab.run(None, 1); return
    bx, by, x = lab.ram('mgBx', 2, True) >> 6, lab.ram('mgBy', 2, True) >> 6, lab.ram('mgHx', 2, True) >> 4
    if abs(by - 148) < 6 and abs(bx - x) < 14:
        lab.press('A', 1)
        if 'tennis' not in shot: lab.run(None, 4); lab.screenshot(f'{out}/65-tennis.png'); shot.add('tennis')
    elif bx > x + 4: lab.run('RIGHT', 1)
    elif bx < x - 4: lab.run('LEFT', 1)
    else: lab.run(None, 1)
check(play_mini(2, tennis), 'the Tennis Coach starts the ball machine')
check(lab.ram('mgRet') == 5 and lab.ram('mgMiss') == 3, f"five returns, then three misses ({lab.ram('mgRet')}, {lab.ram('mgMiss')})")
check(lab.ram('coins', 2) == min(999, coins + 5), f"five coins ({coins} -> {lab.ram('coins', 2)})")
close_box()
# Rams free throws in the Siegel Center: shoot when the needle is in the middle.
travel(lab, N('VCU & Court End'), close_box)
walk((7, 7)); lab.run('UP', 30); lab.run(None, 60); close_box()
check(lab.map == N('The Siegel Center'), f'into the Siegel Center (map {lab.map})')
coins = lab.ram('coins', 2)
def hoops(f):
    i = (lab.ram('mgPh', 2) >> 8) & 63
    if not lab.ram('mgBallOn') and i in (0, 32):
        lab.press('A', 1)
        if 'hoops' not in shot: lab.run(None, 20); lab.screenshot(f'{out}/66-free-throw.png'); shot.add('hoops')
    else: lab.run(None, 1)
check(play_mini(0, hoops), 'the Rams Coach hands you the ball')
check(lab.ram('mgMade') >= 8, f"{lab.ram('mgMade')} of 10 from the line")
check(lab.ram('coins', 2) == min(999, coins + 2 * lab.ram('mgMade')), f"two coins a basket ({coins} -> {lab.ram('coins', 2)})")
close_box()
walk((7, 8)); lab.run('DOWN', 30); lab.run(None, 60); close_box()   # back out to VCU

# The scrolling-road races: steer around what's ahead.
def racer(f):
    if f % 2:
        lab.run(None, 1); return
    y, x, n = lab.ram('rcY', 2), lab.ram('rcX', 2, True) >> 4, lab.ram('rcN')
    target = 128
    for i in range(n):
        sy = lab.ram('obsY', 2, False, i) - y
        if 100 < sy < 220 and not lab.ram('obsHit', 1, False, i):
            ox = lab.ram('obsX', 1, False, i)
            target = ox + 34 if ox < 128 else ox - 34
            break
    lab.run('RIGHT' if target > x + 2 else 'LEFT' if target < x - 2 else None, 2)
MEDAL = ['gold', 'silver', 'bronze']
for name, place, k, shotname in (('Derby Kid', 'Church Hill', 2, '67-soapbox-derby'), ('Trail Cyclist', 'Rocketts Landing', 2, '68-capital-trail'),
                                 ('Race Official', 'Richmond Raceway', 0, '69-raceway')):
    travel(lab, N(place), close_box)
    coins = lab.ram('coins', 2)
    shot.discard('race')
    def step(f):
        if f == 240: lab.screenshot(f'{out}/{shotname}.png')
        racer(f)
    started = play_mini(k, step, 6000)
    medal = lab.ram('rcMedal')
    won = {0: 20, 1: 10, 2: 5}.get(medal, 0)
    check(started and lab.ram('rcY', 2) >= lab.ram('rcLen', 2), f"{name}: down the course in {lab.ram('rcTime', 2) / 60:.1f} s, a {MEDAL[medal] if medal < 3 else '?'} medal")
    check(min(999, coins + won) <= lab.ram('coins', 2) <= min(999, coins + won + 3) and lab.ram('miniBest', 2, False, lab.ram('mgKind')) == lab.ram('rcTime', 2),
          f"{won} coins and a best time ({coins} -> {lab.ram('coins', 2)})")
    close_box()

# Stone House pinball: one coin a game. Flip when the ball comes down to a flipper.
travel(lab, N('Forest Hill Park'), close_box)
walk((7, 6)); lab.run('UP', 30); lab.run(None, 60); close_box()
check(lab.map == N('Stone House Arcade'), f'into the Stone House Arcade (map {lab.map})')
coins = lab.ram('coins', 2)
walk((2, 3)); lab.face('up'); lab.press('A', 20)
for _ in range(30):
    if lab.ram('boxState') in (0, 6): break
    lab.press('A', 6)
check(lab.ram('boxState') == 6 and lab.ram('askKind') == 3, 'a pinball machine: one coin a game')
lab.press('A', 10)
for _ in range(30):
    if lab.ram('miniOn') and lab.ram('mgKind') == 7: break
    lab.run(None, 1)
check(lab.ram('miniOn') and lab.ram('coins', 2) == coins - 1, f"in goes the coin ({coins} -> {lab.ram('coins', 2)})")
flips = 0
for f in range(30000):                   # (a good game goes past 8,000)
    if not lab.ram('miniOn'): break
    if f == 400: lab.screenshot(f'{out}/70-pinball.png')
    x, y, vy = lab.ram('pbX', 2, True) >> 6, lab.ram('pbY', 2, True) >> 6, lab.ram('pbVY', 2, True)
    if lab.ram('pbOn') and 160 < y < 184 and vy > 0 and 80 < x < 176:
        lab.run('B' if x < 128 else 'A', 6); flips += 1
    else: lab.run(None, 1)
score = lab.ram('pbScore', 2)
for _w in range(300):                    # (the table fades, then the street and the payout)
    if _w >= 60 and not lab.ram('miniOn') and lab.ram('boxState'): break
    lab.run(None, 1)
check(not lab.ram('miniOn') and lab.ram('pbBalls') == 0 and score > 0, f'three balls: {score} points, {flips} flips')
check(lab.ram('coins', 2) == coins - 1 + score // 500 and lab.ram('boxState'), f"the machine pays a coin per 500 ({lab.ram('coins', 2)} coins)")
close_box()

# Stage 10, part 3: landmark cards, fishing, frogs.
walk((7, 8)); lab.run('DOWN', 30); lab.run(None, 60); close_box()   # out of the arcade
def ncards(): return bin(lab.ram('cards', 2)).count('1')
check(ncards() == 5, f'five landmark cards from the five bosses ({ncards()})')
travel(lab, N('Carytown'), close_box)
walk((6, 17)); lab.run('UP', 30); lab.run(None, 40); close_box()
lab.poke('coins', 200, 0); lab.poke('coins', 0, 1)
walk((8, 5)); lab.face('up'); lab.press('A', 10)
for idx in (0, 5, 6):   # the Camera, the Fishing Rod, a Landmark Card Pack
    while lab.ram('shopCur') < idx: lab.press('DOWN', 3)
    while lab.ram('shopCur') > idx: lab.press('UP', 3)
    lab.press('A', 60); lab.press('A', 10)
lab.press('B', 10); close_box()
check(lab.ram('hasRod') and ncards() == 6 and lab.ram('hasCamera'), f'Carytown Goods sells a Camera, a Fishing Rod and landmark card packs ({ncards()} cards)')
walk((7, 8)); lab.run('DOWN', 30); lab.run(None, 60); close_box()
# the camera: a photo of the Byrd Theatre for the album
menu_pick(12)
at = carr('photoAt')
mine = [(at[i + 2] * 2, at[i + 3] * 2) for i in range(0, len(at), 4) if at[i] == lab.map]
g = lab.solid_grid()
tx, ty = mine[0]
spot = min(((x, y) for y in range(22) for x in range(32) if not g[y][x]), key=lambda c: abs(c[0] * 16 + 8 - tx) + abs(c[1] * 16 + 8 - ty))
walk(spot); lab.press('B', 20)
lab.screenshot(f'{out}/75-camera.png')
check(lab.ram('photoGot', 1, False, 0) | lab.ram('photoGot', 1, False, 1) | lab.ram('photoGot', 1, False, 2) | lab.ram('photoGot', 1, False, 3),
      f'B with the camera by a landmark: a photo for the album (near {spot})')
close_box()
for _ in range(6):                       # (a message may still be closing: try until the menu is up)
    lab.press('START', 10)
    if lab.ram('boxState') == 5: break
    close_box(); lab.run(None, 10)
items = [lab.ram('menuList', 1, False, i) for i in range(lab.ram('menuN'))]
for _ in range(16):
    if lab.ram('menuCur') >= items.index(98): break
    lab.press('DOWN', 4)
lab.press('A', 60)
lab.screenshot(f'{out}/76-photo-album.png')
_obj, _bg = lab.colour_errors('album')
check(not _obj and not _bg, f"stage 22c: the album's colours are right ({_obj} of the sprites', {_bg} of the pictures' wrong)")
check(lab.ram('miniOn') and 98 in items, 'START, then Photo Album: every landmark, the ones you have taken in colour')
lab.press('B', 60); close_box()
check(not lab.ram('miniOn') and lab.map == N('Carytown'), 'B closes the album')
# the cards in the START menu
lab.wait_ready()                         # (the street may still be fading in after the album)
for _ in range(6):
    lab.press('START', 10)
    if lab.ram('boxState') == 5: break
    close_box(); lab.run(None, 10)
items = [lab.ram('menuList', 1, False, i) for i in range(lab.ram('menuN'))]
for _ in range(14):
    if lab.ram('menuCur') >= items.index(99): break
    lab.press('DOWN', 4)
lab.press('A', 6)
check(lab.ram('boxState') == 8, 'START, then Landmark Cards: the collection')
for _ in range(12):
    if lab.ram('cards', 2) & (1 << lab.ram('cardCur')): break
    lab.press('DOWN', 4)
lab.press('A', 30)
lab.screenshot(f'{out}/71-landmark-card.png')
check(lab.ram('boxState') not in (0, 8), 'A reads the card')
close_box(); lab.press('B', 6); close_box()
# Fishing in Byrd Park: find the water's edge, cast, wait for the bite, then reel without snapping the line
travel(lab, N('Byrd Park & Maymont'), close_box)
menu_pick(11)
g = lab.solid_grid()
wram = None
def cell(x, y):
    return lab.ram('colRam', 1, False, y * 32 + x)
spots = [(x, y, d) for y in range(1, 21) for x in range(1, 31) for d, (dx, dy) in (('up', (0, -1)), ('down', (0, 1)), ('left', (-1, 0)), ('right', (1, 0)))
         if not g[y][x] and cell(x + dx, y + dy) == 12]
px0, py0 = lab.pos
spots.sort(key=lambda q: abs(q[0] * 16 + 8 - px0) + abs(q[1] * 16 + 8 - py0))
caught = 0
set_clock(4500)   # (by day: a night's bats and ghosts nearby mean 'too much commotion to fish'; the game keeps its
                  #  speed now, so the clock has got further by here)
for k in range(6): lab.poke('enAlive', 0, k)   # (MAX_EN)
for x, y, d in spots[:6]:
    try: walk((x, y))
    except RuntimeError: continue
    lab.face(d)
    for _ in range(4):   # a few casts: clear the bait-stealers (and any message that turns up meanwhile)
        close_box()
        lab.press('B', 4)
        if lab.ram('boxState') != 7:
            print('  (cast: box', lab.ram('boxState'), ''.join(chr(((lab.ram('boxMap', 2, False, 2 * 32 + c) & 0x3FF) or 1) + 31) for c in range(32)).strip(), ')', flush=True)
            continue
        for f in range(900):
            ph = lab.ram('fishPh')
            if lab.ram('boxState') != 7: break
            if ph == 1: lab.press('A', 1)
            elif ph == 2 and lab.ram('fishTen', 2) < 60 * 256: lab.press('A', 2)
            else: lab.run(None, 1)
            if f == 300: lab.screenshot(f'{out}/72-fishing.png')
        caught = sum(lab.ram('fishN', 1, False, k) for k in range(5))
        if caught: break
    if caught: break
lab.screenshot(f'{out}/73-a-catch.png')
check(caught >= 1, f"cast into the lake and reel one in ({[lab.ram('fishN', 1, False, k) for k in range(5)]})")
close_box()
# Frogs: out near the water when it rains
lab.poke('wx', 1); lab.poke('wxK', 255); lab.poke('wxNext', 255); lab.poke('wxT', 0xFF); lab.poke('wxT', 0x7F, 1)
got = 0
frog_map = lab.map
for t in range(60):
    lab.run(None, 30)
    lab.poke('hp', lab.ram('hpMax'))     # (out in the rain at night, the bot doesn't fight back while it hunts frogs)
    for k in range(10):
        if lab.ram('pkKind', 1, False, k) == 17:
            back = lab.pos
            poke16('px', lab.ram('pkX', 2, True, k)); poke16('py', lab.ram('pkY', 2, True, k)); lab.run(None, 6)
            poke16('px', back[0]); poke16('py', back[1]); lab.run(None, 2)
            if lab.ram('boxState'):
                if lab.ram('frogs') == 1: lab.screenshot(f'{out}/74-a-frog.png')
                close_box()
    lab.poke('wxT', 0xFF); lab.poke('wxT', 0x7F, 1); lab.poke('wxNext', 255); lab.poke('wx', 1)   # (the weather's own timer doesn't end the rain)
    if lab.ram('frogs') >= 5: break
check(lab.ram('frogs') >= 5, f"frogs come out in the rain: {lab.ram('frogs')} caught")
if lab.map != frog_map: travel(lab, frog_map, close_box)
coins, before = lab.ram('coins', 2), ncards()
for _ in range(3):
    talk_to(2)
    for _ in range(20):
        if not lab.ram('boxState'): break
        lab.press('A', 6)
    if lab.ram('frogsDone'): break
check(lab.ram('frogsDone') and lab.ram('coins', 2) >= min(999, coins + 40) and ncards() == before + 1,   # (and any picked up on the way)
      f"the naturalist counts them: 40 coins and the Maymont card ({ncards()} cards)")
lab.poke('wx', 0); lab.poke('wxK', 0)

# Stage 11: every arrival saves to SRAM. Switch the console off and on: slot 1 is on the title, and CONTINUE puts you back.
travel(lab, N('Broad Street'), close_box)
close_box()
lab.run(None, 20)
where, coins = lab.map, lab.ram('coins', 2)
lab.data.update_ram()
sram = bytes(lab.data.memory.blocks[0x700000][:24])
s16 = lambda o: (sram[o] | sram[o + 1] << 8) - (0x10000 if sram[o + 1] & 0x80 else 0)
pos = (s16(18), s16(20))                 # where the arrival was saved (src/save.c: px at 18, py at 20)
check(sram[:2] in (b'RQ', b'RX') and sram[17] == where, f'arriving saved the game to slot 1 (map {sram[17]} at {pos})')
lab.poke('coins', (coins + 123) & 0xFF); lab.poke('coins', ((coins + 123) >> 8) & 0xFF, 1)   # spent after the save
colours('before the power goes off')
lab.power_cycle()
lab.run(None, 150)
lab.screenshot(f'{out}/90-title-with-a-save.png')
check(lab.ram('saveSlot') == 0 and lab.ram('curSong') == 7, 'switched off and on: the title again')
lab.press('A', 30)                       # slot 1 is used: CONTINUE / ERASE / BACK
lab.screenshot(f'{out}/91-continue.png')
lab.press('A', 120)
check(lab.ram('saveSlot') == 1 and hero_name() == 'Ada', f'CONTINUE loads slot 1 ({hero_name()!r})')
check(lab.map == where and lab.pos == pos, f'back where the game last saved (map {lab.map} at {lab.pos}, saved {where} at {pos})')
check(lab.ram('coins', 2) == coins,
      f"with the saved coins ({lab.ram('coins', 2)}, saved {coins})")
check(lab.ram('frogsDone') == 1 and lab.ram('gameWon') == 1 and lab.ram('hasCamera') == 1, 'and the saved progress: the frogs, the win, the camera')
lab.screenshot(f'{out}/92-continued.png')

# Stage 15a: the quest log, the journal and the bus map, from the START menu.
def menu_open(code):
    close_box()
    if not open_start(): return False
    lst = [lab.ram('menuList', 1, False, i) for i in range(lab.ram('menuN'))]
    if code not in lst: return False
    for _ in range(lst.index(code) - lab.ram('menuCur')): lab.press('DOWN', 4)
    lab.press('A', 10)
    return True
def read_back(state):
    for _ in range(40):
        if lab.ram('boxState') == state: return True
        lab.press('A', 4)
    return False
# Stage 18: L and R, Y's own item, X for the bus map, and the HUD back after the album.
close_box(); lab.wait_ready()
_b = lab.ram('eqItem')
lab.press('R', 6); _r = lab.ram('eqItem'); lab.press('L', 6)
check(_r != _b and lab.ram('eqItem') == _b, f"stage 18: R and L step through the items ({_b}, {_r}, {lab.ram('eqItem')})")
check(open_start(), 'stage 18: START')
_l = [lab.ram('menuList', 1, False, i) for i in range(lab.ram('menuN'))]
for _ in range(40):
    if lab.ram('menuCur') == _l.index(1): break
    lab.press('DOWN' if lab.ram('menuCur') < _l.index(1) else 'UP', 4)
_b = lab.ram('eqItem')
lab.press('Y', 10)
check(lab.ram('eqItemY') == 1 and lab.ram('boxState') == 5, f"stage 18: Y in the menu puts the hook on Y (B had {_b}, now {lab.ram('eqItem')})")
lab.press('B', 10); lab.run(None, 4)
check(lab.ram('oamShown', 1, False, 90) == 2, "stage 18: Y's icon is on the HUD")
_b = lab.ram('eqItem')
for _ in range(4):
    lab.wait_ready(); lab.press('Y', 2)
    if lab.ram('hookSt'): break
check(lab.ram('hookSt') and lab.ram('eqItem') == _b, 'stage 18: Y fires the hook, and B keeps its item')
lab.run(None, 60)
check(menu_open(98), 'stage 18: the album from the menu')
lab.run(None, 100); lab.press('B', 10); lab.run(None, 200); close_box()
check(not lab.ram('miniOn') and all(lab.ram('oamShown', 1, False, k) for k in (0, 10, 86, 90)), 'stage 18: after the album the hearts, the coin and both items are back on the HUD')
check(menu_open(97) and lab.ram('boxState') == 9, 'START: the quest log')
lab.run(None, 30)
lab.screenshot(f'{out}/93-quest-log.png')
for _ in range(9): lab.press('DOWN', 4)
lab.run(None, 30)
lab.screenshot(f'{out}/93-quest-log-2.png')
for _ in range(7): lab.press('DOWN', 4)
lab.press('A', 40)
lab.screenshot(f'{out}/94-what-next.png')
check(lab.ram('boxState') in (1, 2, 3) and read_back(9), "'What next?' reads the hint and comes back to the log")
lab.press('B', 10)
check(menu_open(96) and lab.ram('boxState') == 10, 'the journal lists the stories')
k = next(i for i in range(66) if lab.ram('loreRead', 1, False, i >> 3) >> (i & 7) & 1)
for _ in range(k): lab.press('DOWN', 4)
lab.press('A', 40)
lab.screenshot(f'{out}/95-journal-story.png')
check(lab.ram('boxState') in (1, 2, 3) and read_back(10), f'a story found earlier reads again from the journal (story {k})')
lab.press('B', 10)
check(menu_open(95) and lab.ram('boxState') == 11, 'outdoors, the bus map')
lab.run(None, 16)
lab.screenshot(f'{out}/96-bus-map.png')
lab.press('DOWN', 6)
def ride_letters():
    """Slots showing one of the ride's letters: small sprites on tiles 64-93 (everything else there is 16x16)."""
    return [k for k in range(128) if lab.ram('oamShown', 1, False, k) == 1 and 64 <= lab.ram('oamMemory', 1, False, k * 4 + 2) < 94
            and not lab.ram('oamMemory', 1, False, k * 4 + 3) & 1]
def ride(limit=900):
    """Wait out stage 19's Mode 7 ride: frames it was on the screen."""
    n = 0
    for _ in range(limit):
        lab.run(None, 1)
        if lab.ram('m7On'):
            n += 1
            if n == 60:
                ride.letters = ride_letters()
                ride.shown = [lab.ram('oamShown', 1, False, k) for k in range(34)]
                lab.screenshot(f'{out}/96-mode7-ride.png')
        elif n: break
    lab.run(None, 90)
    return n
lab.press('A', 2)
_n = ride()
check(120 < _n < 800 and not lab.ram('m7On') and not lab.ram('miniOn'), f'stage 19: the bus ride in Mode 7 ({_n} frames), then back to the game')
check(ride.shown[:4] == [2] * 4 and ride.shown[4:] == [1] * len('The Fan') + [0] * (30 - len('The Fan')), f"stage 19b: the bus (four sprites) and the stop's name, a sprite a letter ({ride.shown})")
check(lab.stream_errors(True) == (0, 0), 'stage 19: and the map is right again')
check(len(ride.letters) == len('The Fan') and not ride_letters(), f'stage 19b: none of its letters are left ({ride.letters}, then {ride_letters()})')
check(lab.map == N('The Fan') and not lab.ram('boxState'), f'the Pulse takes you to the Fan (map {lab.map} at {lab.pos})')
lab.screenshot(f'{out}/97-bus-arrived.png')
x, y = lab.pos
lab.run('LEFT', 20)
check(lab.pos != (x, y), 'and you can walk off from the stop')

# Stage 15b: the gold paddle's art, the hurt flash, a bat and a ghost after dark.
lab.poke('goldPaddle', 1)
lab.press('A', 4)
check(lab.ram('padGold') == 1, 'stage 15b: with every pin the paddle is gold')
lab.run(None, 30)
set_clock(16 * 1500)
lab.press('START', 10); lab.press('START', 10)
close_box()
check(menu_open(95), 'the bus map at night')
lab.press('UP', 6); lab.press('A', 2); lab.run(None, 60)
lab.press('A', 2)
_n = ride()
check(_n < 120 and not lab.ram('m7On'), f'stage 19: any button skips the ride ({_n} frames more)')
night_foes = [lab.enemy(k)['type'] for k in range(8) if lab.enemy(k)['alive']]
lab.screenshot(f'{out}/98-night-foes.png')
check(5 in night_foes and 6 in night_foes, f'after dark a bat and a ghost are out (map {lab.map}: {night_foes})')

# Stage 15c: everyday Richmond. Fireflies on Belle Isle at night, then by day: a dog from the shelter in Manchester,
# a hidden stash, the row house furnished, cooking and the picnic basket, Old Pompey at the Jefferson.
import re as _re
_h = open(os.path.join(root, 'maps.h')).read()
_tab = lambda nm: [int(v) for v in _re.search(nm + r'\[[^\]]*\] = \{([^}]*)\}', _h).group(1).split(',')]
owIdx, secX, secY = _tab('owIdx'), _tab('owSecX'), _tab('owSecY')
travel(lab, N('Belle Isle'), close_box)
lab.run(None, 60)
lab.screenshot(f'{out}/99-fireflies.png')
check(lab.ram('flyOn') == 1, 'stage 15c: fireflies over Belle Isle at night')
set_clock(4500); lab.run(None, 4)
travel(lab, N('Manchester'), close_box)
k = next(i for i in range(lab.ram('npcCount')) if lab.ram('npcX', 2, True, i) // 16 == 20 and lab.ram('npcY', 2, True, i) // 16 == 18)
talk_to(k)
for _ in range(30):
    if lab.ram('boxState') in (0, 6): break
    lab.press('A', 6)
check(lab.ram('boxState') == 6 and lab.ram('askN') == 4, 'the shelter volunteer offers a pup: four names')
lab.press('A', 10); close_box()
check(lab.ram('dogName') == 1, f"you adopt BISCUIT ({lab.ram('dogName')})")
walk((14, 12))
for k in range(6): lab.poke('enAlive', 0, k)   # (it runs after a pest nearby, off the screen too)
lab.run(None, 120)
lab.screenshot(f'{out}/100-the-dog.png')
_d = abs((lab.ram('dogX', 2, True) >> 4) - lab.pos[0]) + abs((lab.ram('dogY', 2, True) >> 4) - lab.pos[1])
check(lab.ram('oamShown', 1, False, 64) != 0 and _d < 48, f'the dog follows you ({_d} px away)')
# Stage 20: player 2 is the dog
_h = lab.pos
for _n, _v in (('dogX', _h[0] * 16), ('dogY', _h[1] * 16)):   # (right behind the hero)
    lab.poke(_n, _v & 0xFF, 0); lab.poke(_n, (_v >> 8) & 0xFF, 1)
lab.run2('START', 3); lab.run(None, 12)
check(lab.ram('dogP2') == 1 and not lab.ram('boxState'), 'stage 20: START on the second pad takes the dog')
_d = abs((lab.ram('dogX', 2, True) >> 4) - _h[0]) + abs((lab.ram('dogY', 2, True) >> 4) - _h[1])
check(lab.banner() == 'PLAYER 2 IS THE DOG!' and _d >= 16 and lab.ram('oamShown', 1, False, 91) == 1,
      f'stage 21: the banner says so ({lab.banner()!r}), and the dog is out from behind the hero ({_d} px) with a 2 over it')
for k in range(6): lab.poke('enAlive', 0, k)
_x = lab.ram('dogX', 2, True) >> 4
lab.run2('LEFT', 15)
_x1 = lab.ram('dogX', 2, True) >> 4
check(_x1 < _x - 10 and lab.pos == _h, f'stage 20: the second pad moves the dog ({_x} -> {_x1}) and not the hero')
for _b in ('LEFT', 'DOWN'):
    lab.run2(_b, 90)
check(0 <= (lab.ram('dogX', 2, True) >> 4) - lab.ram('camX', 2, True) < 128 and 0 <= (lab.ram('dogY', 2, True) >> 4) - lab.ram('camY', 2, True) < 112
      and lab.ram('oamShown', 1, False, 64) != 0, 'stage 20: the dog stays on the screen')
_x, _y = lab.ram('dogX', 2, True), lab.ram('dogY', 2, True)
for _n, _v in (('enX', _x + 128), ('enY', _y)):
    lab.poke(_n, _v & 0xFF, 0); lab.poke(_n, (_v >> 8) & 0xFF, 1)
for _n, _v in (('enType', 0), ('enHp', 1), ('enFlash', 0), ('enKt', 0), ('enStun', 200), ('enAlive', 1)): lab.poke(_n, _v, 0)
lab.run2('B', 3); lab.run(None, 2)
check(not lab.ram('enAlive'), 'stage 20: and bites')
for k in range(10):
    if lab.ram('pkKind', 1, False, k) in (1, 2): lab.poke('pkKind', 0, k)   # (what it dropped: the next check counts coins)
lab.run2('START', 3); lab.run(None, 5)
check(lab.ram('dogP2') == 0, 'stage 20: START again and it follows you')
lab.run(None, 12)
_s = [lab.banner()]
for _ in range(400):   # (the first one was still up: it comes back after this one)
    for k in range(6): lab.poke('enAlive', 0, k)
    lab.run(None, 1)
    if lab.banner() and lab.banner() != _s[-1]: _s.append(lab.banner())
check(_s[0] == 'THE DOG FOLLOWS YOU AGAIN.' and not lab.ram('oamShown', 1, False, 91) and (len(_s) > 1 or not lab.ram('toastQN')),
      f'stage 21: and the banner changes at once, the others after it ({_s})')
o = owIdx[lab.map]
coins = lab.ram('coins', 2)
poke16('px', secX[o] * 16 + 8); poke16('py', secY[o] * 16 + 8); lab.run(None, 10)
check(lab.ram('secretGot', 1, False, o >> 3) >> (o & 7) & 1 and lab.ram('coins', 2) >= min(999, coins + 25),
      f"a hidden stash by the trees: 25 coins ({coins} -> {lab.ram('coins', 2)})")
close_box()
for i in range(1, 5): lab.poke('shopOwned', 1, i)      # (the rug, the fern, the fish tank and the piano, as if bought)
lab.poke('shopOwned', 1, 16)                            # (and the picnic basket: the market's first item)
lab.poke('ingr', 1, 0); lab.poke('ingr', 1, 1)          # (a ham and a bag of flour)
travel(lab, N('The Fan'), close_box)
lab.walk_to_cell(4, 17); lab.run('UP', 30); lab.run(None, 40)
check(lab.map == N('Your Row House'), 'home')
lab.run(None, 30)
walk((8, 6)); lab.run(None, 30)
lab.screenshot(f'{out}/101-home.png')
walk((10, 2)); lab.face('up'); lab.press('A', 20)
check(lab.ram('boxState') == 6 and lab.ram('askKind') == 6, 'the stove: what to cook')
lab.press('A', 10); close_box()
check(lab.ram('foodN', 1, False, 1) == 1 and lab.ram('ingr', 1, False, 0) == 0, 'a ham biscuit, into the basket')
lab.poke('hp', 2)
check(menu_open(94) and lab.ram('boxState') == 6, 'START: the picnic basket')
lab.screenshot(f'{out}/102-basket.png')
lab.press('DOWN', 6); lab.press('A', 10)
check(lab.ram('hp') >= 8, f"the biscuit: three hearts back ({lab.ram('hp')})")
close_box()
# Stage 15d: the calendar. October brings the Folk Festival; Friday nights, the curator on Broad Street; awards.
check(9 <= lab.ram('dayNum', 2) < 400, f"stage 15d: the calendar runs (day {lab.ram('dayNum', 2)})")
def npc_at(tx, ty):
    return next((i for i in range(lab.ram('npcCount')) if lab.ram('npcX', 2, True, i) // 16 == tx and lab.ram('npcY', 2, True, i) // 16 == ty), None)
def npc_by_talk(name, code):
    # a person's cell from the map's own data (data/m*.wld, the record's q_need: tools/snesconv.py SPECIAL_TALK)
    h = open(os.path.join(root, 'maps.h')).read()
    d = lambda k: int(h.split(f'#define {k} ')[1].split()[0])
    w = open(os.path.join(root, 'data', f'm{lab.map_named(name)}.wld'), 'rb').read()
    for k in range(w[d('WLD_NNPC')]):
        r = w[d('WLD_NPCS') + k * d('NPC_REC'):]
        if r[8] == code: return {'tx': r[0], 'ty': r[1]}
host = npc_by_talk("Canal Walk & Brown's Island", 24)
cur_n = npc_by_talk('Broad Street', 25)
lab.walk_to_cell(7, 8); lab.run('DOWN', 40); lab.run(None, 40); close_box()   # (out of the row house)
lab.poke('dayNum', 27); lab.poke('dayNum', 0, 1)         # October 1st
set_clock(4500); lab.run(None, 4)
travel(lab, N("Canal Walk & Brown's Island"), close_box)
coins = lab.ram('coins', 2)
talk_to(npc_at(host['tx'], host['ty'])); 
for _ in range(20):
    if not lab.ram('boxState'): break
    lab.press('A', 6)
check(lab.ram('coins', 2) == min(999, coins + 30), f"the Folk Festival host hands out 30 coins ({coins} -> {lab.ram('coins', 2)})")
lab.poke('dayNum', 32)                                   # a Friday
lab.poke('hp', lab.ram('hpMax'))                         # (into the night with full hearts: this is about the calendar)
set_clock(15 * 1500); lab.run(None, 4)
travel(lab, N('Broad Street'), close_box)
k = npc_at(cur_n['tx'], cur_n['ty'])
check(k is not None, 'First Friday night: the curator is out on Broad Street')
lab.screenshot(f'{out}/104-first-friday.png')
talk_to(k); close_box()
check(lab.ram('galleryAsk') == 1, 'she asks you to find three paintings')
lab.poke('paintGot', 7); coins = lab.ram('coins', 2)
talk_to(k); close_box()
check(lab.ram('galleryDone') == 1 and lab.ram('coins', 2) == min(999, coins + 50), 'all three found: 50 coins and the show goes up')
set_clock(4500); lab.run(None, 30)
for _ in range(10):                      # (night: keep the ghosts from ending it)
    lab.poke('hp', lab.ram('hpMax')); lab.run(None, 30)
check(sum(bin(lab.ram('awardGot', 1, False, i)).count('1') for i in range(4)) >= 10, f"awards come in ({[lab.ram('awardGot', 1, False, i) for i in range(4)]})")
check(menu_open(93) and lab.ram('boxState') == 12, 'START: the awards')
lab.screenshot(f'{out}/105-awards.png')
close_box()
travel(lab, N('Broad Street'), close_box); close_box(); lab.run(None, 30)
# the boss rush and New Game+, from the title
lab.power_cycle(); lab.run(None, 150)
lab.press('A', 30)
lab.screenshot(f'{out}/106-won-slot.png')
lab.press('RIGHT', 6); lab.press('RIGHT', 6); lab.press('A', 120)
check(lab.ram('rushOn') == 1 and lab.ram('hpMax') == 20, f"RUSH: every boss in a row, with all your gear (map {lab.map})")
lab.run(None, 60); close_box(); lab.run(None, 30)
lab.screenshot(f'{out}/107-boss-rush.png')
lab.poke('inv', 0); lab.poke('hp', 1)
for _ in range(600):
    if lab.ram('boxState'): break
    lab.run(None, 1)
for _ in range(30):
    if not lab.ram('boxState'): break
    lab.press('A', 6)
lab.run(None, 120)
check(lab.ram('rushOn') == 0 and lab.ram('saveSlot') == 1, f"when it's over, back to your own game (map {lab.map})")
lab.power_cycle(); lab.run(None, 150)
c0 = lab.ram('cards', 2)
lab.press('A', 30); lab.press('RIGHT', 6); lab.press('A', 60)
for _ in range(40):
    if lab.map == 11 and not lab.ram('boxState'): break
    lab.press('A', 6)
check(lab.ram('ngLevel') == 1 and not lab.ram('hasLantern') and lab.ram('gameWon') == 0, 'NG+: a new game, foes hit harder')

# Stage 15e: Spanish. SELECT on the title switches the language; it's kept over a power cycle.
def box_row(r):
    return ''.join(chr(((lab.ram('boxMap', 2, False, r * 32 + c) & 0x3FF) or 1) + 31) for c in range(32))
lab.power_cycle(); lab.run(None, 150)
check(lab.ram('lang') == 0, 'the game starts in English')
lab.press('SELECT', 20)
check(lab.ram('lang') == 1, 'SELECT on the title: Spanish')
lab.screenshot(f'{out}/108-titulo.png')
lab.power_cycle(); lab.run(None, 150)
check(lab.ram('lang') == 1, 'the language is kept in SRAM')
lab.press('A', 30); lab.press('A', 120)
for _ in range(40):
    if not lab.ram('boxState'): break
    lab.press('A', 6)
lab.run(None, 30)
check(menu_open(97) and lab.ram('boxState') == 9, 'START: the quest log, in Spanish')
lab.run(None, 20)
check('MISIONES' in box_row(1), f"its header is Spanish ({box_row(1)!r})")
lab.screenshot(f'{out}/109-misiones.png')
for _ in range(20):
    if lab.ram('qCur') == 16: break
    lab.press('DOWN', 4)
lab.press('A', 60)
row = box_row(2) + box_row(3) + box_row(4)
check(any(w in row for w in (' el ', 'la ', ' de ', ' en ', ' que ')), f'reading it: Spanish text ({row.strip()!r})')
lab.screenshot(f'{out}/110-que-sigue.png')
close_box()

# Stage 23: the Pump House. (In English again, outdoors, by the menu's way in for now.)
lab.poke('lang', 0)
close_box()
def cell_at(x, y): return lab.ram('colRam', 1, False, y * 32 + x)
def way(x, y):
    try: lab.path((x, y))
    except RuntimeError: return False
    return True
def valve():
    walk((2, 12)); lab.steer_to(2 * 16 + 8, 12 * 16 + 8, 60); lab.face('up'); lab.wait_ready(); lab.press('A', 2)
    b = lab.ram('waterBusy')
    for _ in range(400):
        if not lab.ram('waterBusy'): break
        lab.run(None, 1)
    lab.run(None, 30)
    return b
def view(x, y):   # (from the middle of a cell, so the scroll is the same each time)
    walk((x, y)); lab.steer_to(x * 16 + 8, y * 16 + 8, 60); lab.face('up'); lab.run(None, 240 if lab.banner() else 40)
    for _ in range(150):   # (a banner would be in both pictures: up to four can be due, three seconds each)
        if not lab.banner(): break
        lab.run(None, 30)
    return screen(), lab.shown_scroll()
_from = lab.map
check(menu_open(92), 'stage 23: the Pump House from the menu')
lab.run(None, 150); close_box()
check(lab.map == N('Pump Hall') and lab.ram('waterOn') and not lab.ram('waterN') and lab.stream_errors() == (0, 0, 0), f'stage 23: the Pump Hall, the water low (map {lab.map})')
check(way(11, 4) and not way(5, 2) and cell_at(8, 3) == 1, 'stage 23: low, the basin floor can be walked, and not the north ledge')
_low, _s0 = view(13, 11)
check(valve() == 1 and lab.ram('waterN') == 20, 'stage 23: the valve fills the basin')
check(way(5, 2) and not way(6, 6) and cell_at(6, 6) == 12 and cell_at(8, 3) == 0, 'stage 23: high, the raft is a way to the north ledge, and the basin is water')
_high, _s1 = view(13, 11)
_y = 288 + 32 - _s0[1] - 1   # (the first line below the basin's rail)
check(_s0 == _s1 and 0 < _y < 200 and abs(_high[_y:] - _low[_y:]).max() <= 8, "stage 23: and nothing south of it looks any different (BG2 repeats: the water used to be on the wall too)")
check((abs(_high[16:_y - 40, :120] - _low[16:_y - 40, :120]).max(axis=2) > 24).mean() > .2, 'stage 23: but the basin does')
walk((8, 6)); lab.run(None, 20)
lab.screenshot(f'{out}/112-pump-hall.png')
_v = lab.vram_wram()[0]
check(all(bool(_v[(0x5C00 + r * 32 + c) * 2] | _v[(0x5C00 + r * 32 + c) * 2 + 1]) == (r < 20 and not 16 <= c < 20) for r in range(32) for c in range(32)),
      'stage 23: the water is all over the basin but for the raft')
walk((8, 12)); lab.run('DOWN', 40); lab.run(None, 150); close_box()
check(lab.map == _from and not lab.ram('waterOn') and not lab.ram('hdmaWater') and lab.stream_errors(True) == (0, 0), f'stage 23: back outside, with no water (map {lab.map})')
check(menu_open(92), 'stage 23: in again')
lab.run(None, 150); close_box()
check(lab.ram('waterN') == 20 and cell_at(8, 3) == 0 and cell_at(6, 6) == 12, 'stage 23: the water is as it was left')
check(valve() == 2 and not lab.ram('waterN') and way(11, 4) and not way(5, 2) and cell_at(10, 6) == 1, 'stage 23: the valve drains it')
walk((8, 12)); lab.run('DOWN', 40); lab.run(None, 150); close_box()

# Stage 22: a save from each released ROM (tools/savefixture.py makes them) still loads, every field in its place,
# and what the rooms added since save comes back too. Last: it puts another game's save in the cartridge.
import glob
import savefixture
NEW_SPACE = {'roomFlags': (79, 16), 'roomBraz': (79, 16), 'keys': (8, 2), 'chestOpen': (6, 2), 'linkOpen': (3, 1), 'pickupGot': (2, 1)}
def new_space():
    return {n: [lab.ram(n, 1, False, a + i) for i in range(k)] for n, (a, k) in NEW_SPACE.items()}
def cartridge(save):
    lab.power_cycle()
    for i, v in enumerate(save): lab.data.memory.assign(0x700000 + i, '|u1', v)
    savefixture.continue_slot1(lab)
_saves = sorted(glob.glob(f'{root}/tools/saves/*.srm'))
check(len(_saves) > 0, f'stage 22: saves from released ROMs to try ({len(_saves)})')
for _f in _saves:
    _want = json.load(open(_f[:-4] + '.json'))
    cartridge(open(_f, 'rb').read())
    _got = savefixture.read(lab)
    _bad = [n for n in _want if _got[n] != _want[n]]
    check(lab.ram('saveSlot') == 1 and not _bad, f'stage 22: the {os.path.basename(_f)[:-4]} save loads, {len(_want)} fields right (wrong: {_bad})')
    check(not any(any(v) for v in new_space().values()), 'stage 22: with nothing in what newer rooms save')
_x, _want = 1, {}
for _n, (_a, _k) in NEW_SPACE.items():
    _want[_n] = list(range(_x, _x + _k)); _x += _k
    for i, v in enumerate(_want[_n]): lab.poke(_n, v, _a + i)
close_box()
travel(lab, N('Carytown'), close_box); lab.run(None, 120)   # (arriving saves)
lab.power_cycle(); savefixture.continue_slot1(lab)
check(lab.ram('saveSlot') == 1 and new_space() == _want, 'stage 22: what newer rooms save comes back after a power cycle')
sys.exit(0 if ok else 1)
