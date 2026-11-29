#!/usr/bin/env python3
"""Music and sound effects for the SNES: Impulse Tracker modules for SNESMOD (smconv).

The web game sequences its own chiptunes (js/music.js): each song is a lead line on a
square wave, a bass line on a triangle and a drum line (k kick, s snare, h hat), one token
per eighth note ('-' holds, '.' rests). Here each song becomes a 3-channel .it module with
looped single-cycle square and triangle samples and one-shot drum samples, one row per
eighth note (speed 12, tempo = bpm).

Sound effects are the web game's sfx()/tune() calls rendered into short samples, all in one
effects module (SNESMOD plays them with spcEffect; module 0 must be the effects).

usage: mkaudio.py build/export/music.json data/audio
writes data/audio/effects.it, one <song>.it per song, and data/audio/sfx.h
"""
import json
import math
import os
import random
import struct
import sys

SONG_ORDER = ['city', 'south', 'dungeon', 'boss', 'forge', 'win', 'title', 'night']

# ---------------------------------------------------------------- waveforms

CYCLE = 32          # samples in one cycle of the looped tone samples
C4 = 261.6256       # web C4 plays as IT C-5 (note 60)


def square_cycle():
    return [96 if i < CYCLE // 2 else -96 for i in range(CYCLE)]


def triangle_cycle():
    out = []
    for i in range(CYCLE):
        ph = i / CYCLE
        v = 4 * ph - 1 if ph < .5 else 3 - 4 * ph
        out.append(round(v * 120))
    return out


# ---- stage 16: SNES-style instruments (the web's square/triangle chip sound, made richer). One cycle each,
# looped; their shape over time comes from IT volume envelopes (SNESMOD plays those), and the leads go through
# the DSP's echo.

def additive(n, harmonics):
    """one cycle of n samples from [(harmonic, amplitude, phase)], scaled to +-112"""
    out = [sum(a * math.sin(2 * math.pi * h * i / n + ph) for h, a, ph in harmonics) for i in range(n)]
    peak = max(abs(v) for v in out) or 1
    return [round(v / peak * 112) for v in out]


def lead_cycle():
    # a soft brass/string: a sawtooth's harmonics rolled off (the bright edge of the square, without its buzz)
    return additive(64, [(h, (1 / h) * (0.86 ** (h - 1)), 0) for h in range(1, 13)])


def flute_cycle():
    # the night song's lead: nearly a sine, a little breath of 2nd and 3rd
    return additive(64, [(1, 1, 0), (2, .18, .3), (3, .06, 1.1)])


def pad_cycle():
    # strings for the held chords: odd and even harmonics, softer than the lead
    return additive(64, [(1, 1, 0), (2, .45, .5), (3, .3, 1.0), (4, .18, 1.7), (5, .1, .2), (6, .06, 2.4)])


def bass_cycle():
    # a round electric bass: fundamental, some 2nd and 3rd
    return additive(32, [(1, 1, 0), (2, .38, 0), (3, .16, 0), (4, .05, 0)])


def noise(n, seed):
    r = random.Random(seed)
    return [r.uniform(-1, 1) for _ in range(n)]


def kick(rate):
    """a punchier kick than the web's: a sine falling 160 -> 45 Hz, a click on top, decaying over .2 s"""
    n = int(rate * .22)
    out, ph = [], 0.0
    r = random.Random(7)
    for i in range(n):
        t = i / rate
        f = 160 * (45 / 160) ** min(1, t / .1)
        ph += 2 * math.pi * f / rate
        click = r.uniform(-1, 1) * max(0, 1 - t / .006) * .5
        out.append((math.sin(ph) + click) * (.002) ** (t / .22))
    peak = max(abs(v) for v in out)
    return [round(v / peak * 124) for v in out]


def snare(rate):
    """a snare: a 190 Hz body under band-limited noise, the noise lasting longer"""
    n = int(rate * .18)
    r = random.Random(1)
    out, lp, ph = [], 0.0, 0.0
    for i in range(n):
        t = i / rate
        lp = lp * .55 + r.uniform(-1, 1) * .45
        ph += 2 * math.pi * 190 / rate
        out.append(lp * (.003) ** (t / .18) * .9 + math.sin(ph) * (.001) ** (t / .07) * .6)
    peak = max(abs(v) for v in out)
    return [round(v / peak * 116) for v in out]


def filtered_noise(rate, dur, hp, bp, seed):
    """web drum('s'/'h'): noise through a band-pass (snare) or high-pass (hat), decaying"""
    n = int(rate * dur)
    src = noise(n, seed)
    out, lp, prev = [], 0.0, 0.0
    for i, w in enumerate(src):
        if hp:
            y = w - prev          # crude high-pass
            prev = w
        else:
            lp = lp * .6 + w * .4  # crude band-pass: low-pass, then take off the lows
            y = lp - prev * .5
            prev = lp
        out.append(y * (.001) ** (i / n))
    peak = max(abs(v) for v in out) or 1
    return [round(v / peak * 110) for v in out]


def pad16(data, fill=0):
    while len(data) % 16:
        data.append(fill)
    return data

# ---------------------------------------------------------------- sound effects


def osc(kind, f, t):
    ph = (f * t) % 1
    if kind == 'square':
        return 1 if ph < .5 else -1
    if kind == 'triangle':
        return 4 * ph - 1 if ph < .5 else 3 - 4 * ph
    if kind == 'sawtooth':
        return 2 * ph - 1
    return math.sin(2 * math.pi * ph)


def render_sfx(parts, rate):
    """parts: list of (start s, freq Hz or (f0, f1), dur s, wave, gain); web sfx() decays exponentially"""
    end = max(s + d for s, f, d, w, g in parts)
    n = int(end * rate) + 1
    buf = [0.0] * n
    for s, f, d, w, g in parts:
        i0 = int(s * rate)
        for i in range(int(d * rate)):
            t = i / rate
            ff = f if not isinstance(f, tuple) else f[0] * (f[1] / f[0]) ** (t / d)
            env = (.0001 / g) ** (t / d) if g > 0 else 0
            if i0 + i < n:
                buf[i0 + i] += osc(w, ff, t) * g * env
    peak = max(abs(v) for v in buf) or 1
    return pad16([round(v / peak * 112) for v in buf])


def tune(seq, wave='square', step=1.0):
    """web tune(): notes one after another, each decaying over 95% of its length"""
    parts, t = [], 0.0
    for f, d in seq:
        if f:
            parts.append((t, f, d * .95, wave, .045))
        t += d
    return parts


def effects(music):
    J, S, F = music['jing'], music['secret'], music['fanfare']
    # name, parts, playback rate (Hz, a multiple of 4000), volume 0..15
    return [
        ('SWING', [(0, (1200, 700), .08, 'triangle', .04)], 16000, 9),
        ('HIT', [(0, 1500, .05, 'square', .03)], 16000, 10),
        ('CLANK', [(0, 1100, .1, 'square', .05), (0, 1650, .06, 'square', .02)], 16000, 10),
        ('HURT', [(0, 140, .18, 'sawtooth', .04)], 8000, 13),
        ('KILL', [(0, 90, .2, 'sawtooth', .06)], 8000, 12),
        ('COIN', [(0, 1200, .05, 'square', .04), (.05, 1600, .08, 'square', .04)], 16000, 9),
        ('HEART', [(0, 800, .1, 'triangle', .04)], 16000, 11),
        ('TALK', [(0, 700, .03, 'square', .04)], 16000, 7),
        ('MENU', [(0, 600, .02, 'square', .04)], 16000, 7),
        ('FUSE', [(0, 300, .05, 'square', .04)], 8000, 9),
        ('BOOM', [(0, (60, 40), .4, 'sawtooth', .1), (0, 110, .3, 'square', .06)], 8000, 14),
        ('JING', tune(J), 8000, 11),
        ('SECRET', tune(S), 8000, 11),
        ('SHOT', [(0, 520, .06, 'square', .04)], 16000, 8),
        ('SLAM', [(0, (80, 50), .4, 'sawtooth', .08)], 8000, 14),
        ('FANFARE', tune(F, 'triangle'), 8000, 12),
        ('HORN', [(0, 440, .12, 'square', .03)], 8000, 9),        # a car stopping for you (web updLife)
        ('FLAP', [(0, 1300, .04, 'square', .01)], 16000, 6),      # a pigeon taking off
        ('CHAL', [(0, 988, .06, 'triangle', .04)], 16000, 10),    # a challenge token, lamp or mural (web chalProgress)
        ('GO', tune([[523, .08], [784, .08], [1047, .16]], 'square'), 8000, 11),   # a challenge starts
        ('FAIL', [(0, 150, .3, 'sawtooth', .04)], 8000, 12),      # time's up
    ]

# ---------------------------------------------------------------- IT writer

NOTE_CUT = 254


def parse_note(tok):
    names = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    k = names[tok[0]]
    rest = tok[1:]
    if rest[0] == '#':
        k += 1
        rest = rest[1:]
    elif rest[0] == 'b':
        k -= 1
        rest = rest[1:]
    return 12 * (int(rest) + 1) + k      # web C4 -> IT C-5 (60)


def toks(s):
    return [t for t in s.replace('|', ' ').split() if t]


class Sample:
    def __init__(self, name, data, c5speed, vol, loop=False, env=None, sus=None):
        """env: [(tick, volume 0-64)] for the instrument's volume envelope; sus: the node it holds on until the
        note's released (a note off), then it plays on to the end"""
        self.name, self.data, self.c5, self.vol, self.loop = name, data, c5speed, vol, loop
        self.env, self.sus = env, sus


def write_it(path, title, samples, patterns, speed, tempo, channels, pans=None, message=None):
    """samples: [Sample]; patterns: list of rows, each a list of per-channel (note, inst, vol) or None;
    pans: each channel's pan 0-64; message: the song message (SNESMOD reads its echo settings there)"""
    n_ord = len(patterns) + 1
    n_ins = n_smp = len(samples)
    n_pat = len(patterns)
    hdr = bytearray()
    hdr += b'IMPM' + title.encode()[:25].ljust(26, b'\0')
    msg = (message.replace('\n', '\r') + '\0').encode() if message else b''
    hdr += struct.pack('<HHHHHHHHH', 0x0410, n_ord, n_ins, n_smp, n_pat, 0x0214, 0x0214, 1 | 4 | 8, 1 if msg else 0)
    hdr += struct.pack('<BBBBBBHII', 128, 48, speed, tempo, 128, 0, len(msg), 0, 0)   # (the message's offset: below)
    hdr += bytes([(pans[i] if pans and i < len(pans) else 32) if i < channels else 32 | 128 for i in range(64)])
    hdr += bytes([64] * 64)
    assert len(hdr) == 0xC0
    orders = bytes(list(range(n_pat)) + [255])
    table_at = 0xC0 + n_ord
    body_at = table_at + 4 * (n_ins + n_smp + n_pat)
    ins_blobs, smp_hdrs, smp_data, pat_blobs = [], [], [], []
    for i, s in enumerate(samples):
        b = bytearray(b'IMPI' + b'\0' * 12 + b'\0')
        b += bytes([0, 0, 0]) + struct.pack('<H', 0) + bytes([0, 0, 128, 32, 0, 0])   # (no instrument pan: the channel's)
        b += struct.pack('<H', 0x0214) + bytes([1, 0]) + b'\0' * 26 + bytes([0, 0, 0, 0]) + struct.pack('<H', 0)
        for n in range(120):
            b += bytes([n, i + 1])
        env = bytearray(82)
        if s.env:
            env[0] = 1 | (4 if s.sus is not None else 0)
            env[1] = len(s.env)
            if s.sus is not None:
                env[4] = env[5] = s.sus
            for k, (tick, v) in enumerate(s.env):
                env[6 + 3 * k] = v
                env[7 + 3 * k:9 + 3 * k] = struct.pack('<H', tick)
        b += bytes(env) + b'\0' * (82 * 2)
        b += b'\0' * (554 - len(b))
        ins_blobs.append(bytes(b))
    for p in patterns:
        packed = bytearray()
        for row in p:
            for ch, ev in enumerate(row):
                if ev is None:
                    continue
                note, inst, vol = ev
                mask = 1 | (2 if inst else 0) | (4 if vol is not None else 0)
                packed += bytes([(ch + 1) | 0x80, mask, note])
                if inst:
                    packed += bytes([inst])
                if vol is not None:
                    packed += bytes([vol])
            packed += b'\0'
        pat_blobs.append(struct.pack('<HH', len(packed), len(p)) + b'\0' * 4 + bytes(packed))
    off = body_at
    ins_off = []
    for b in ins_blobs:
        ins_off.append(off)
        off += len(b)
    smp_off = []
    for s in samples:
        smp_off.append(off)
        off += 0x50
    data_off = []
    for s in samples:
        data_off.append(off)
        off += len(s.data)
    pat_off = []
    for b in pat_blobs:
        pat_off.append(off)
        off += len(b)
    out = bytearray(hdr + orders)
    out += b''.join(struct.pack('<I', o) for o in ins_off + smp_off + pat_off)
    for b in ins_blobs:
        out += b
    for i, s in enumerate(samples):
        flags = 1 | (16 if s.loop else 0)
        h = bytearray(b'IMPS' + b'\0' * 12 + b'\0')
        h += bytes([64, flags, s.vol]) + s.name.encode()[:25].ljust(26, b'\0') + bytes([1, 32])
        h += struct.pack('<IIIIIII', len(s.data), 0, len(s.data) if s.loop else 0, s.c5, 0, 0, data_off[i])
        h += bytes([0, 0, 0, 0])
        assert len(h) == 0x50
        out += h
    for s in samples:
        out += bytes((v + 256) % 256 for v in s.data)
    for b in pat_blobs:
        out += b
    assert len(out) == off
    if msg:
        out[0x38:0x3C] = struct.pack('<I', len(out))
        out += msg
    open(path, 'wb').write(out)


ECHO = """[[SNESMOD]]
edl 4
efb 44
evol 30 30
efir 80 40 8 0 0 0 0 0
eon 1 2 5
"""

NOTE_OFF = 255


def song_module(name, song, path):
    """stage 16: five channels: the lead and a detuned copy of it (left and right: a wider, chorused sound), the
    bass, the drums, and held string chords on each bar's bass note; echo on the leads and the strings"""
    L, B, D = toks(song['lead']), toks(song['bass']), toks(song['drum'])
    n = max(len(L), len(B))
    rate = 16000
    lead_tri = song['lt'] == 'triangle'
    c4 = round(64 * C4)
    if lead_tri:   # the night song: a breathy flute
        lead = Sample('flute', flute_cycle(), c4, 40, True, [(0, 0), (4, 60), (20, 52), (34, 0)], 2)
        chorus = Sample('flute2', flute_cycle(), round(c4 * 1.005), 16, True, [(0, 0), (6, 50), (20, 44), (34, 0)], 2)
    else:
        lead = Sample('lead', lead_cycle(), c4, 30, True, [(0, 0), (2, 64), (10, 50), (30, 44), (42, 0)], 3)
        chorus = Sample('lead2', lead_cycle(), round(c4 * 1.006), 14, True, [(0, 0), (3, 56), (12, 44), (30, 40), (42, 0)], 3)
    samples = [
        lead, chorus,
        Sample('bass', bass_cycle(), round(32 * C4), 50, True, [(0, 64), (6, 46), (30, 30), (36, 0)], 2),
        Sample('kick', pad16(kick(rate)), rate, 64),
        Sample('snare', pad16(snare(rate)), rate, 34),
        Sample('hat', pad16(filtered_noise(rate, .035, True, 7000, 2)), rate, 12),
        Sample('strings', pad_cycle(), c4, 15, True, [(0, 0), (24, 40), (40, 36), (64, 0)], 2),
    ]
    rows = []
    for i in range(n):
        row = [None] * 5
        for ch, line, inst in ((0, L, 1), (2, B, 3)):
            t = line[i % len(line)] if line else '.'
            if t == '.':
                prev = line[(i - 1) % len(line)] if line else '.'
                row[ch] = (NOTE_OFF, 0, None) if prev != '.' else None
            elif t != '-':
                row[ch] = (parse_note(t), inst, None)
        if row[0]:   # the chorus copy follows the lead
            row[1] = (row[0][0], 2 if row[0][1] else 0, None)
        if D:
            d = D[i % len(D)]
            if d in 'ksh':
                row[3] = (60, {'k': 4, 's': 5, 'h': 6}[d], None)
        if i % 8 == 0 and B:   # a held chord note for the bar: its first bass note, an octave up
            bar = [B[(i + k) % len(B)] for k in range(8)]
            root = next((t for t in bar if t not in '.-'), None)
            row[4] = (parse_note(root) + 12, 7, None) if root else (NOTE_OFF, 0, None)
        rows.append(row)
    patterns = [rows[i:i + 64] for i in range(0, len(rows), 64)]
    write_it(path, name, samples, patterns, 12, song['bpm'], 5, pans=[18, 46, 32, 32, 32], message=ECHO)


def main():
    music = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    fx = effects(music)
    samples = [Sample(name.lower(), render_sfx(parts, rate), rate, 64) for name, parts, rate, vol in fx]
    # an effects module still needs a pattern
    write_it(os.path.join(out, 'effects.it'), 'effects', samples, [[[None]]], 6, 125, 1)
    for name in SONG_ORDER:
        song_module(name, music['songs'][name], os.path.join(out, name + '.it'))
    h = ['/* generated by tools/mkaudio.py: sound effects for spcEffect, and the songs */',
         '#ifndef RCQ_SFX_H', '#define RCQ_SFX_H']
    for i, (name, parts, rate, vol) in enumerate(fx):
        h.append(f'#define SFX_{name} {i}')
    h.append(f'#define SFX_COUNT {len(fx)}')
    h.append('static const u8 sfxPitch[%d] = {%s}; /* 1 = 4 kHz */' % (len(fx), ', '.join(str(r // 4000) for _, _, r, _ in fx)))
    h.append('static const u8 sfxVol[%d] = {%s};' % (len(fx), ', '.join(str(v) for *_, v in fx)))
    for i, name in enumerate(SONG_ORDER):
        h.append(f'#define SONG_{name.upper()} {i + 1}   /* module number: 0 is the effects */')
    h.append('#endif')
    open(os.path.join(out, 'sfx.h'), 'w').write('\n'.join(h) + '\n')
    for f in sorted(os.listdir(out)):
        print(f, os.path.getsize(os.path.join(out, f)))


if __name__ == '__main__':
    main()
