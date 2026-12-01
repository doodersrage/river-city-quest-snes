#!/usr/bin/env python3
"""The Spanish the web game's translations leave out (stage 24b): names, titles, challenge names, and the messages that
came out half in English. Run it after snesconv.py (and extrarooms.py): it rewrites data/m*.wle, sys_es.txt,
jour_es.txt and shops_es.bin, and src/lang_es.h (the texts' offsets, and the ROM's own strings from ui_es.py). Running it again changes nothing.
Usage: spanish.py          rewrite them
       spanish.py --check  only look for English left in the Spanish (CI)
A rule is kept even when its English isn't found, so it stops (SystemExit) if one was never used on a fresh conversion:
the web game's text may have changed."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLS, LINES = 28, 4
CODES = dict(zip('áéíóúñü¿¡', range(137, 146)))
BACK = {v: k for k, v in CODES.items()}

# English title or speaker -> Spanish (28 letters at most). The people are as the game's own Spanish speaks of them;
# where it doesn't say, the name doesn't either. Names of places stay as they are in Richmond.
TITLES = {
    'Archivist': 'Archivista', 'Artist': 'Artista', 'Attendant': 'Personal de la sala', 'Ballplayer': 'Beisbolista',
    'Bandleader': 'Dirección de la banda', 'Brewer': 'Cervecero', 'Capitol Guide': 'Guía del Capitolio',
    'Carillon Caretaker': 'Cuidadora del Carillón', 'Cemetery Keeper': 'Guarda del cementerio', 'Curator': 'Curadora',
    'Derby Kid': 'Peque del derby', 'Kayaker': 'Kayakista', 'Local': 'Residente', 'Market Grocer': 'Puesto del mercado',
    'Melon Vendor': 'Puesto de sandías', 'Mural Painter': 'Muralista', 'Musician': 'Artista musical',
    'Naturalist': 'Naturalista', 'Neighbor': 'Gente de al lado', 'Old Captain': 'Viejo capitán', 'Organist': 'Organista',
    'Park Ranger': 'Guardaparques', 'Reenactor': 'Recreación histórica', 'Regular': 'Cliente habitual',
    'River Historian': 'Historiador del río', 'Runner': 'Corredora', 'Shelter Volunteer': 'Refugio de animales',
    'Shopkeeper': 'Tienda', 'Teller': 'Ventanilla del banco', 'Ticket Agent': 'Taquilla', 'Trail Cyclist': 'Ciclista',
    'Traveler': 'De viaje', 'Waiter': 'Servicio de mesa',
    'C&O Engine 231': 'Locomotora 231 de C&O', 'Engine 231': 'Locomotora 231', 'Capital Since 1780': 'Capital desde 1780',
    'Carousel Horse': 'Caballo de carrusel', 'Civil Rights Memorial': 'Monumento a los derechos',
    'Department Store Row': 'Los grandes almacenes', "Eliza Poe's Grave": 'La tumba de Eliza Poe',
    'First Electric Streetcars': 'Los primeros tranvías', 'Gas Lamp': 'Farol de gas',
    "Houdon's Washington": 'El Washington de Houdon', 'Imperial Easter Eggs': 'Los huevos imperiales',
    "Bojangles' Traffic Light": 'El semáforo de Bojangles', "Mayo's Bridge": 'El puente de Mayo',
    'Lewis Ginter Botanical Garde': 'Jardín Lewis Ginter', 'The Byrd Theatre': 'El Teatro Byrd',
    'The Carillon': 'El Carillón', 'The Church Hill Tunnel': 'El túnel de Church Hill',
    'The Granite Pyramid': 'La pirámide de granito', 'The Iron Dog': 'El perro de hierro',
    'The Old Stone House': 'La Old Stone House', 'The Quarry Pond': 'El estanque de la cantera',
    'The Richmond Slave Trail': 'Ruta de los esclavizados', 'The Richmond Vampire': 'El Vampiro de Richmond',
    'The Poe Museum': 'El Museo Poe', 'James River Bateaux': 'Los bateaux del James',
    'Virginia State Capitol': 'Capitolio de Virginia', 'Main Street Station': 'Estación Main Street',
    'Atlantic Sturgeon': 'Esturión del Atlántico', 'Landmark Cards': 'Postales', 'Fishing': 'Pesca', 'Frog': 'Rana',
    'Furnace Hall': 'Sala de los hornos', 'Quarry Pond': 'Estanque de la cantera', "The Raven's Roost": 'El nido del Cuervo',
    'The Great Bell': 'La gran campana', 'Bateau Part': 'Pieza del bateau', 'City Pin': 'Pin de la ciudad',
    'Stone House Arcade': 'Recreativos Stone House', 'Mail': 'Correo', 'Trophy Shelf': 'Estante de trofeos',
    'Fireflies': 'Luciérnagas', 'Ham Biscuit': 'Pan con jamón', 'Brunswick Stew': 'Guiso Brunswick',
    "Sally Bell's Box Lunch": "Almuerzo de Sally Bell's",
    # (these were cut off at 28 letters)
    'Black History Museum': 'Museo Afroamericano', 'Science Museum of Virginia': 'Museo de Ciencias',
    'The View That Named Richmond': 'La vista que dio el nombre', "Ukrop's Rainbow Cookies": 'Las galletas arcoíris',
    'Virginia Museum of Fine Arts': 'Museo de Bellas Artes', 'Virginia Museum of History &': 'Museo de Historia y Cultura',
    # the challenges
    'Shag Flies': 'Atrapa las pelotas', 'Lost Taps': 'Chapas perdidas', 'Melon Roundup': 'Sandías a la fuga',
    'Monument Avenue 10K': '10K de Monument Avenue', 'Richmond History Quiz': 'Concurso de historia',
    'Market Rats': 'Ratas en el mercado', 'Lost Lures': 'Señuelos perdidos', 'Restless Spirits': 'Espíritus inquietos',
    'River Cleanup': 'Limpieza del río', 'Crab Catch': 'A por cangrejos', 'Last Trolley': 'El último tranvía',
    'Mural Hunt': 'Busca los murales',
}

# English page -> Spanish page, whole (lines joined by spaces)
PAGES = {
    'Box lunches, made fresh every morning since the 1920s. One is 6 coins. Want one?':
        'Almuerzos en caja, hechos cada mañana desde los años veinte. Uno cuesta 6 monedas. ¿Quieres uno?',
    "You'll need 6 coins for a box lunch.": 'Necesitas 6 monedas para un almuerzo.',
    'Any luck with the paintings? Two on Broad Street, one over in Jackson Ward.':
        '¿Encontraste los cuadros? Hay dos en Broad Street y uno en Jackson Ward.',
    'A painted wooden horse from the old amusement park, its paint long faded.':
        'Un caballo de madera del viejo parque de atracciones, con la pintura ya gastada.',
    'You press a key. The whole theatre hums.': 'Pulsas una tecla. Todo el teatro vibra.',
    'Twenty coins!': '¡Veinte monedas!',
    'It sits right where the hill buried it in 1925, rusted and silent.':
        'Sigue donde la colina la enterró en 1925, oxidada y en silencio.',
    'You did it!': '¡Lo lograste!',
    'Snap landmarks to fill your album!': '¡Haz fotos de lugares famosos para llenar tu álbum!',
    'Delivered to your row house in the Fan.': 'Entregado en tu casa del Fan.',
    'Delivered. Fish you catch will swim in it.': 'Entregada. Los peces que pesques nadarán en ella.',
    'A fine rod. Use it on B at the water.': 'Una buena caña. Úsala con B junto al agua.',
    'You got a landmark card!': '¡Conseguiste una postal!',
    'A big satchel. You can carry more baseballs and kegs now.':
        'Una bolsa grande. Ahora puedes llevar más pelotas y barriles.',
    'Your bottle is full of ginger beer.': 'Tu botella está llena de cerveza de jengibre.',
    'Ten baseballs.': 'Diez pelotas de béisbol.', 'Four powder kegs.': 'Cuatro barriles de pólvora.',
    'A basket, with a cupcake in it!': '¡Una cesta, con un cupcake dentro!',
    'In the basket it goes.': 'A la cesta.', 'One Virginia ham.': 'Un jamón de Virginia.',
    'One bag of flour.': 'Una bolsa de harina.', 'One bag of sugar.': 'Una bolsa de azúcar.',
    'A Hanover tomato.': 'Un tomate de Hanover.',
}

# what's left of the English inside a Spanish page -> Spanish
STONE = {'Granite': 'granito', 'Iron': 'hierro', 'Brick': 'ladrillo', 'Bronze': 'bronce'}
PART = {'oar': 'el remo', 'pole': 'la pértiga', 'tiller': 'el timón'}
CARDS = {"Virginia State Capitol": 'el Capitolio', "St. John's Church": "St. John's", 'Main Street Station': 'Main Street Station',
         'The Byrd Theatre': 'el Teatro Byrd', 'Virginia Museum of Fine Arts': 'el museo de arte', 'Belle Isle': 'Belle Isle',
         'Hollywood Cemetery': 'Hollywood Cemetery', 'The Poe Museum': 'el Museo Poe', 'The Carillon': 'el Carillón',
         'Tredegar Iron Works': 'la Fundición Tredegar', 'Maymont': 'Maymont', 'Atlantic Sturgeon': 'el esturión'}
RULES = [(re.compile(a), b) for a, b in (
    (r'You found the (Granite|Iron|Brick|Bronze) Keystone!', lambda m: f'¡Encontraste la piedra clave de {STONE[m[1]]}!'),
    (r'Encontraste la pieza del bateau: (oar|pole|tiller)!', lambda m: f'¡Encontraste {PART[m[1]]} del bateau!'),
    (r'\((\d+) of (3|4)\)', r'(\1 de \2)'),
    (r'\((\d+) of 14 pins\)', r'(\1 de 14 pines)'),
    (r'\(\+(\d+) coins\)', r'(+\1 monedas)'),
    (r'You caught a bluegill!', '¡Pescaste un pez sol!'),
    (r'You caught a lobina negra!', '¡Pescaste una lobina negra!'),
    (r'You caught a blue catfish!', '¡Pescaste un bagre azul!'),
    (r'You caught an American shad!', '¡Pescaste un sábalo!'),
    (r'You caught an esturión del Atlántico!', '¡Pescaste un esturión del Atlántico!'),
    (r'¡Conseguiste: (.+) card!', lambda m: f'¡Conseguiste la postal: {CARDS[m[1]]}!'),
    (r'\bFrom un sobre de cartas en la tienda', 'De un sobre de cartas de la tienda'),
    (r'\bFrom vence\b', 'Vence'), (r'\bFrom ayuda\b', 'Ayuda'), (r'\bFrom pesca\b', 'Pesca'),
    (r'One heart back\.', 'Un corazón más.'), (r'Four hearts back\.', 'Cuatro corazones más.'),
    (r'Mmm\. (Galleta arcoíris|Almuerzo en caja de Sally Bell\'s)!', r'Mmm. ¡\1!'),
    (r'From The Archivist:', 'De la archivista:'), (r'From The Historian:', 'De la historiadora:'),
    (r'From The River Historian:', 'Del historiador del río:'), (r'From The Naturalist:', 'De la naturalista:'),
    (r'From The Derby Kid:', 'Del derby de Libby Hill:'), (r'From The Curator:', 'De la curadora:'),
    (r'(Haz menos de|Beat) (\d:\d\d\.\d) for gold', r'Haz menos de \2 para ganar el oro'),
    (r'"I know not what course others may take; but as for me, give me liberty or give me death!"',
     '"No sé qué camino tomarán otros; pero, en cuanto a mí, ¡denme la libertad o denme la muerte!"'),
    (r'\bBISCUIT is yours! BISCUIT', '¡GALLETA ya es de tu familia! GALLETA'),
    (r'\b(JAMES|PEANUT|ROSIE) is yours! \1', r'¡\1 ya es de tu familia! \1'),
    (r'\x01 and the Fog', '\x01 y la Niebla'),
)]
# Words that are Spanish too, or part of a name: not English left over
FINE = set('''a me la once no son he has de en final animal real local museum capital hotel honor gas cables chocolate golf
kayak kayaks bateau bateaux mural murales cupcake pin pines bus picnic pinball derby jazz festival hospital tour plural
conductor of and upon funnel cake canal club general'''.split())
used = set()


def decode(b):
    return ''.join(BACK.get(c, chr(c)) for c in b)


def encode(t):
    return bytes(CODES[c] if c in CODES else ord(c) for c in t)


def flow(text):
    """a page's words -> its lines, in as many boxes as they need"""
    lines, cur = [], ''
    for w in text.split(' '):
        if len(w) > COLS:
            raise SystemExit(f'too long for a line: {w!r}')
        if cur and len(cur) + 1 + len(w) > COLS:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip(' ')
    lines.append(cur)
    return ['\n'.join(lines[k:k + LINES]) for k in range(0, len(lines), LINES)]


def fix(title_en, body_en, title, body):
    """one entry's Spanish, put right"""
    if title_en in TITLES:
        used.add(title_en)
        title = TITLES[title_en]
        if len(title) > COLS:
            raise SystemExit(f'title too long: {title!r}')
    whole = body_en.replace('\n', ' ').replace('\x0c', ' ')
    if whole in PAGES:
        used.add(whole)
        return title, '\x0c'.join(flow(PAGES[whole]))
    out, pages, changed = [], body.split('\x0c'), False
    for p in pages:
        flat = p.replace('\n', ' ')
        new = flat
        if flat in PAGES:
            used.add(flat)
            new = PAGES[flat]
        for rx, to in RULES:
            new, n = rx.subn(to, new)
            if n:
                used.add(rx.pattern)
        out += [p] if new == flat else flow(new)
        changed |= new != flat
    if not changed:
        # (something that runs over from one box to the next: the whole of it, as one)
        flat = body.replace('\n', ' ').replace('\x0c', ' ')
        new = flat
        for rx, to in RULES:
            new, n = rx.subn(to, new)
            if n:
                used.add(rx.pattern)
        if new != flat:
            return title, '\x0c'.join(flow(new))
    return title, '\x0c'.join(out)


def entry(d, p):
    a = d.index(b'\0', p)
    b = d.index(b'\0', a + 1)
    return decode(d[p:a]), decode(d[a + 1:b])


def path(*p):
    return os.path.join(ROOT, *p)


def read(*p):
    with open(path(*p), 'rb') as f:
        return f.read()


def offsets(header, name):
    return list(map(int, re.search(name + r'\[\d+\] = \{([^}]*)\}', header)[1].split(',')))


def unescape(t):
    """a C string's inside -> bytes"""
    def one(m):
        e = m[1]
        return {'n': '\n', 'f': '\f'}.get(e) or (chr(int(e, 8)) if e[0] in '01234567' else e)
    return re.sub(r'\\([0-7]{3}|.)', one, t).encode('latin-1')


def escape(b):
    return '"' + ''.join({10: '\\n', 12: '\\f', 34: '\\"', 92: '\\\\'}.get(c) or (chr(c) if 32 <= c < 127 else '\\%03o' % c) for c in b) + '"'


PLAIN = str.maketrans('ÁÉÍÓÚÑÜ', 'AEIOUNU')          # (the font has no capitals with accents)
WIDE = {'loreTitle': 27, 'cardName': 27, 'photoCap1': 32, 'photoCap2': 32, 'creditLine': 32, 'photoWrap': COLS}


def ui_table(lang):
    """src/lang_es.h's pairs again: the ones there, and every string in the source that ui_es.py has, line breaks and
    all. (They used to become '?', so a string with one was never found.)"""
    import glob
    from ui_es import UI_ES
    strings = r'"((?:[^"\\\n]|\\.)*)"'

    def array(name):
        return [unescape(x) for x in re.findall(strings, re.search(name + r'\[\d+\] = \{(.*?)\};', lang, re.S)[1])]
    pairs = dict(zip(array('uiEn'), array('uiEs')))
    source = set()
    for f in glob.glob(path('src', '*.c')) + [path('maps.h')]:
        source |= {unescape(x) for x in re.findall(strings, open(f, encoding='latin-1').read())}
    for en, es in UI_ES.items():
        k, v = en.encode('latin-1'), encode(es.translate(PLAIN))
        broken = k.replace(b'\n', b'?').replace(b'\x0c', b'?')
        if broken != k:
            pairs.pop(broken, None)
        if k in source and k != v:
            pairs[k] = v
    long = []
    for name, most in WIDE.items():
        for x in re.findall(strings, re.search(name + r'\[\d+\] = \{(.*?)\};', open(path('maps.h')).read(), re.S)[1]):
            es = pairs.get(unescape(x), b'')
            if any(len(l) > most for l in es.split(b'\n')):
                long.append(f'{name} ({most}): {decode(es)!r}')
    if long:
        raise SystemExit('too long for ' + '\n             '.join(long))
    keys = sorted(pairs)
    for name, vals in (('uiEn', keys), ('uiEs', [pairs[k] for k in keys])):
        new = f'{name}[{len(keys)}] = {{{", ".join(map(escape, vals))}}};'
        lang = re.sub(name + r'\[\d+\] = \{.*?\};', lambda m: new, lang, count=1, flags=re.S)
    return re.sub(r'#define UI_N \d+', f'#define UI_N {len(keys)}', lang)


def collect(apply):
    """every (where, English, Spanish) entry, and with apply() the files to write"""
    files = {}
    head = open(path('maps.h')).read()
    for m in range(int(re.search(r'#define MAP_COUNT (\d+)', head)[1])):     # (the rooms extrarooms.py adds, too)
        e, s = read('data', f'm{m}.wld'), read('data', f'm{m}.wle')
        n = e[705]
        if s[705] != n:
            raise SystemExit(f'm{m}: {n} texts in English, {s[705]} in Spanish')
        blob, texts = bytearray(s[:766 + 2 * n]), []
        at = len(blob)
        for k in range(n):
            o = 766 + 2 * k
            te, be = entry(e, e[o] | e[o + 1] << 8)
            ts, bs = apply(f'm{m}', te, be, *entry(s, s[o] | s[o + 1] << 8))
            t = encode(ts) + b'\0' + encode(bs) + b'\0'
            blob[o], blob[o + 1] = at & 255, at >> 8
            texts.append(t)
            at += len(t)
        files[f'data/m{m}.wle'] = bytes(blob) + b''.join(texts)
    lang = open(path('src', 'lang_es.h'), encoding='latin-1').read()
    for bank, en, es in (('sys', 'sysEn', 'sysEs'), ('jour', 'jourEn', 'jourEs')):
        e, s = read('data', bank + '.txt'), read('data', bank + '_es.txt')
        oe, os_, blob, new = offsets(lang, en), offsets(lang, es), bytearray(), []
        for a, b in zip(oe, os_):
            te, be = entry(e, a)
            ts, bs = apply(bank, te, be, *entry(s, b))
            new.append(len(blob))
            blob += encode(ts) + b'\0' + encode(bs) + b'\0'
        if len(blob) > 0x7F00:
            raise SystemExit(f'{bank}_es.txt is {len(blob)} bytes, over one bank')
        files[f'data/{bank}_es.txt'] = bytes(blob)
        lang = re.sub(es + r'\[\d+\] = \{[^}]*\}', f'{es}[{len(new)}] = {{{", ".join(map(str, new))}}}', lang)
    files['src/lang_es.h'] = ui_table(lang).encode('latin-1')
    # the shops: fixed records, each with where its message starts
    base = int(re.search(r'#define SHOP_MSGS (\d+)', head)[1])
    e, s = read('data', 'shops.bin'), read('data', 'shops_es.bin')
    blob, msgs, at = bytearray(s[:base]), bytearray(), 0
    while at < base:
        count = e[at + 24]
        at += 26
        for _ in range(count):
            oe, os_ = e[at + 34] | e[at + 35] << 8, s[at + 34] | s[at + 35] << 8
            te, be = entry(e, base + oe)
            ts, bs = apply('shop', te, be, *entry(s, base + os_))
            blob[at + 34], blob[at + 35] = len(msgs) & 255, len(msgs) >> 8
            msgs += encode(ts) + b'\0' + encode(bs) + b'\0'
            if blob[at + 21:at + 29] == b'NO BOTTL':
                blob[at + 21:at + 29] = b'BOTELLA?'
            at += 36
    files['data/shops_es.bin'] = bytes(blob + msgs)
    return files


def check():
    """English left in the Spanish: a small word that's in an entry's English too, or a message that's the same"""
    bad = []

    def look(where, te, be, ts, bs):
        def words(t):
            return set(re.findall(r"(?<![\w'])[a-z][a-z']*(?![\w])", t.replace('\n', ' ').replace('\x0c', ' ')))
        w = words(be) & words(bs) - FINE
        if w or (be == bs and re.search('[a-z]{3}', be)):
            bad.append(f'{where}: {ts!r} {sorted(w)} {bs[:90]!r}')
        if len(ts) >= COLS:
            bad.append(f'{where}: {ts!r} fills the line: cut off?')
        if any(len(l) > COLS for p in bs.split('\x0c') for l in p.split('\n')) or \
           any(p.count('\n') >= LINES for p in bs.split('\x0c')):
            bad.append(f"{where}: {ts!r} doesn't fit the box: {bs[:90]!r}")
        return ts, bs
    collect(look)
    for b in bad:
        print('FAIL ', b)
    print('ok   ' if not bad else 'FAIL ', f'the Spanish text: {len(bad)} with English left in them, or that do not fit the box')
    return 1 if bad else 0


def main():
    if '--check' in sys.argv:
        return check()
    fresh = b'You did it!' in read('data', 'sys_es.txt')
    files = collect(lambda where, *a: fix(*a))
    for name, b in files.items():
        if read(*name.split('/')) != b:
            with open(path(*name.split('/')), 'wb') as f:
                f.write(b)
            print('wrote', name, len(b))
    if fresh:
        idle = [x for x in list(TITLES) + list(PAGES) + [r.pattern for r, _ in RULES] if x not in used]
        for x in idle:
            print('never used:', repr(x))
    return check()


if __name__ == '__main__':
    sys.exit(main())
