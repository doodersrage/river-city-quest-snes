#!/usr/bin/env python3
"""Sanity-check a built ROM: size, LoROM header, title and checksum, and that its data isn't out of date; and the C it's
built from, for "|| !", which 816-tcc compiles wrong.
Usage: romcheck.py RiverCityQuest.sfc"""
import glob, os, re, sys

rom = open(sys.argv[1], 'rb').read()
ok = True


def check(cond, msg):
    global ok
    print(('ok   ' if cond else 'FAIL ') + msg)
    ok &= bool(cond)


check(len(rom) == 128 * 0x8000, f'size is 4 MB ({len(rom)} bytes)')
h = rom[0x7FC0:0x7FE0]
title = h[:21].decode('ascii', 'replace').strip(' \x00')
check(title == 'RIVER CITY QUEST', f'title "{title}"')
check(h[0x15] & 0x0F == 0, f'LoROM map mode (${h[0x15]:02X})')
comp = h[0x1C] | h[0x1D] << 8
csum = h[0x1E] | h[0x1F] << 8
check(comp ^ csum == 0xFFFF, f'checksum ${csum:04X} / complement ${comp:04X}')
total = sum(rom) & 0xFFFF
check(total == csum, f'checksum matches contents (${total:04X})')
check(h[0x16] == 0x02 and h[0x18] == 0x03, f'battery-backed 8 KB SRAM for saves (type ${h[0x16]:02X}, size ${h[0x18]:02X})')
reset = rom[0x7FFC] | rom[0x7FFD] << 8
check(reset >= 0x8000, f'reset vector ${reset:04X}')


def or_nots(text):
    """The lines of C with "|| !x". 816-tcc gets it wrong whatever x is (a || !b is false whenever a is true, in an if
    or as a value): stage 22b. "!a || b", "&& !b", "!=" and "|| b == 0" are right. Comments and strings don't count."""
    def blank(m): return re.sub(r'[^\n]', ' ', m.group(0))
    text = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', blank, text, flags=re.S)
    return [text.count('\n', 0, m.end()) + 1 for m in re.finditer(r'\|\|[\s(]*!(?!=)', text)]


for sample, n in (('a || !b', 1), ('a ||\n  !f(b)', 1), ('a || (!b && c)', 1), ('!a || b', 0), ('a || b != c', 0), ('a && !b', 0),
                  ('a || b == 0', 0), ('/* a || !b */', 0), ('s = "a || !b";', 0)):
    if len(or_nots(sample)) != n: check(False, f'the check for "|| !" itself: {sample!r}')
src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
found = [f'{os.path.basename(p)}:{n}' for p in sorted(glob.glob(f'{src}/*.c') + glob.glob(f'{src}/*.h'))
         for n in or_nots(open(p, encoding='latin-1').read())]
check(not found, f'no "|| !" in the C, which the compiler gets wrong ({", ".join(found) or "none"}): write "|| x == 0"')

# the files maps.asm and src/*.asm pack in whole: all there, as they are now (make doesn't rebuild maps.obj when one changes, and a ROM with
# old text and new offsets reads its messages from the middle)
root = os.path.dirname(src)
packed = sorted({f for p in [os.path.join(root, 'maps.asm')] + glob.glob(f'{src}/*.asm')
                 for f in re.findall(r'\.incbin "(?:\.\./)?(data/[^"]+)"\s*(?:;.*)?$', open(p, encoding='latin-1').read(), re.M)})
old = [f for f in packed if open(os.path.join(root, f), 'rb').read() not in rom]
check(packed and not old, f"all {len(packed)} data files packed in whole are in the ROM as they are now ({', '.join(old[:4]) or 'none old'}): remove the .obj files and build again")
sys.exit(0 if ok else 1)
