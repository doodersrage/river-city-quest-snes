#!/usr/bin/env python3
"""Music only the SNES game has, for some of the neighbourhoods (stage 24): original tunes, in the same form as the web
game's songs (see mkaudio.py: a token an eighth note, '-' holds, '.' rests) and made into modules the same way.
Usage: areasongs.py data/audio   (run it after mkaudio.py; writes <song>.it and areasongs.h)
It checks each song first: every bar eight eighths, every note in its range, every bass note one of its chord's, and
no lead note on the first or third beat a semitone from one of the chord's that it isn't itself."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkaudio

FIRST = len(mkaudio.SONG_ORDER) + 1      # the first module number after the web game's songs

CHORDS = {
    'G': 'G B D', 'C': 'C E G', 'D': 'D F# A', 'Em': 'E G B', 'Am': 'A C E', 'Bm': 'B D F#', 'D7': 'D F# A C',
    'Dm7': 'D F A C', 'G7': 'G B D F', 'Cmaj7': 'C E G B', 'A7': 'A C# E G', 'Fmaj7': 'F A C E', 'Fm6': 'F G# C D',
    'Em7': 'E G B D', 'B7': 'B D# F# A', 'F': 'F A C', 'C#dim': 'C# E G A#',
}

SONGS = {
    # the parks: a flute over a rocking bass
    'park': dict(bpm=92, lt='triangle', drum='h . h . h . h .',
                 chords='G Em C D G Em Am D7  C D Bm Em Am D7 G G',
                 lead='''
 D5 - B4 - G4 - A4 B4 | B4 - - - G4 - E4 -   | E4 - G4 - C5 - B4 A4 | A4 - - - . . D4 -
 G4 - B4 - D5 - E5 D5 | E5 - - - B4 - G4 -   | C5 - B4 A4 E4 - G4 - | F#4 - - - A4 - C5 -
 E5 - D5 - C5 - G4 -  | F#4 - A4 - D5 - - -  | D5 - C5 B4 F#4 - A4 - | G4 - - - . . B4 -
 C5 - A4 - E4 - A4 -  | D5 - C5 - A4 - F#4 - | G4 - - - B4 - D5 -   | G4 - - - - - . .''',
                 bass='''
 G2 - D3 - B2 - D3 - | E2 - B2 - G2 - B2 - | C3 - G2 - E2 - G2 -  | D3 - A2 - F#2 - A2 -
 G2 - D3 - B2 - D3 - | E2 - B2 - G2 - B2 - | A2 - E2 - C3 - E2 -  | D3 - A2 - C3 - F#2 -
 C3 - G2 - E2 - G2 - | D3 - A2 - F#2 - A2 - | B2 - F#2 - D3 - F#2 - | E2 - B2 - G2 - B2 -
 A2 - E2 - C3 - E2 - | D3 - A2 - C3 - F#2 - | G2 - D3 - B2 - D3 - | G2 - D2 - G2 - . .'''),
    # Jackson Ward: a walking bass under a tune that comes in off the beat
    'jazz': dict(bpm=138, lt='square', drum='k . h . s . h h',
                 chords='Dm7 G7 Cmaj7 A7 Dm7 G7 Cmaj7 Cmaj7  Fmaj7 Fm6 Em7 A7 Dm7 G7 Cmaj7 A7',
                 lead='''
 . F4 A4 - C5 - A4 F4   | B4 - . G4 F4 - D4 -   | E4 - G4 B4 G4 - E4 -  | A4 - G4 - E4 - C#4 -
 . D4 F4 A4 C5 - D5 -   | B4 - G4 - F4 - . D4   | G4 - - E4 G4 - B4 -   | C5 - - - . . G4 A4
 C5 - A4 - F4 - A4 C5   | D5 - C5 - G#4 - F4 -  | G4 - B4 D5 B4 - G4 -  | E4 - G4 - A4 - C#5 -
 D5 - - C5 A4 - F4 -    | G4 - B4 - D5 - F5 -   | E5 - - C5 G4 - E4 -   | A4 - . E4 G4 - C#5 -''',
                 bass='''
 D2 - F2 - A2 - C3 - | G2 - B2 - D3 - F3 -  | C3 - B2 - G2 - E2 - | A2 - C#3 - E3 - G2 -
 D2 - F2 - A2 - C3 - | G2 - F2 - D2 - B2 -  | C3 - G2 - E2 - G2 - | C3 - B2 - G2 - E2 -
 F2 - A2 - C3 - E3 - | F2 - G#2 - C3 - D3 - | E3 - D3 - B2 - G2 - | A2 - G2 - E2 - C#3 -
 D2 - F2 - A2 - C3 - | G2 - B2 - D3 - F3 -  | C3 - G2 - E2 - C3 - | A2 - E2 - G2 - C#3 -'''),
    # Hollywood Cemetery: slow and sparse, a flute in the minor
    'grave': dict(bpm=72, lt='triangle', drum='. . . . . . h .',
                  chords='Em C Am B7 Em C Am B7  G D C B7 Am Em B7 Em',
                  lead='''
 . . B4 - E5 - - -   | G4 - - - E4 - G4 -    | A4 - - - C5 - B4 A4  | F#4 - - - D#4 - F#4 -
 . . E5 - B4 - - -   | C5 - - - G4 - E4 -    | A4 - C5 - E5 - C5 -  | B4 - - - F#4 - D#4 -
 D5 - - - B4 - G4 -  | A4 - - - F#4 - A4 -   | G4 - - - E4 - C4 -   | D#4 - F#4 - A4 - B4 -
 C5 - - - A4 - E4 -  | G4 - - - B4 - E4 -    | F#4 - A4 - B4 - D#4 - | E4 - - - - - . .''',
                  bass='''
 E2 - - - B2 - - - | C3 - - - G2 - - - | A2 - - - E2 - - - | B2 - - - F#2 - - -
 E2 - - - G2 - - - | C3 - - - E2 - - - | A2 - - - C3 - - - | B2 - - - D#2 - - -
 G2 - - - D3 - - - | D3 - - - A2 - - - | C3 - - - G2 - - - | B2 - - - A2 - - -
 A2 - - - E2 - - - | E2 - - - B2 - - - | B2 - - - F#2 - - - | E2 - - - - - . .'''),
}

# which neighbourhood plays which (the game's own map numbers; the rest keep the web game's songs)
WHERE = {'park': (1, 2, 15, 16), 'jazz': (7,), 'grave': (17,)}


def check(name, s):
    pc = {'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11}
    chords = s['chords'].split()
    for part, lo, hi in (('lead', 'C4', 'G5'), ('bass', 'D2', 'G3')):
        bars = [b.split() for b in s[part].replace('\n', '|').split('|') if b.split()]
        assert len(bars) == len(chords) and all(len(b) == 8 for b in bars), (name, part, [len(b) for b in bars])
        lo, hi = mkaudio.parse_note(lo), mkaudio.parse_note(hi)
        for k, (bar, ch) in enumerate(zip(bars, chords)):
            tones = {pc[n] for n in CHORDS[ch].split()}
            for i, t in enumerate(bar):
                if t in '-.':
                    continue
                n = mkaudio.parse_note(t)
                assert lo <= n <= hi, (name, part, k + 1, t, 'out of range')
                if part == 'bass':
                    assert n % 12 in tones, (name, 'bass', k + 1, t, ch)
                elif i % 4 == 0:
                    assert n % 12 in tones or not {(n + 1) % 12, (n - 1) % 12} & tones, (name, 'lead', k + 1, t, 'clashes with', ch)
    return len(chords)


def main():
    out = sys.argv[1]
    for name, s in SONGS.items():
        bars = check(name, s)
        mkaudio.song_module(name, dict(s, bass=s['bass'].replace('\n', ' '), lead=s['lead'].replace('\n', ' ')),
                            os.path.join(out, name + '.it'))
        print(f"{name}: {bars} bars, {bars * 4 * 60 / s['bpm']:.0f} seconds")
    song = [0] * 24
    h = ['/* generated by tools/areasongs.py: the songs after the web game\'s (data/audio/sfx.h) */',
         '#ifndef RCQ_AREASONGS_H', '#define RCQ_AREASONGS_H']
    for k, name in enumerate(SONGS):
        h.append(f'#define SONG_{name.upper()} {FIRST + k}')
        for m in WHERE[name]:
            song[m] = FIRST + k
    h.append('static const u8 areaSong[24] = {%s}; /* by outdoor map; 0: its usual song */' % ', '.join(map(str, song)))
    h.append('#endif')
    with open(os.path.join(out, 'areasongs.h'), 'w') as f:
        f.write('\n'.join(h) + '\n')


if __name__ == '__main__':
    main()
