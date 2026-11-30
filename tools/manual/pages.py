"""The manual's pages, as HTML (see build.py). Everything here was checked against the game's source (main, 07e9c92)."""

pages, toc = [], []


def img(n, style=''):
    return f'<img src="assets/{n}.png" alt="" style="{style}">'


def shot(n, cap='', crop=False, alt='', ratio='256/190', at='top'):
    """a screenshot; crop leaves off the bottom of the picture"""
    st = f'object-fit:cover;object-position:{at};aspect-ratio:{ratio}' if crop else ''
    c = f'<figcaption>{cap}</figcaption>' if cap else ''
    return f'<figure><img class="shot" src="shots/{n}.png" alt="{alt or cap}" style="{st}">{c}</figure>'


def k(s):
    return f'<span class="k">{s}</span>'


def page(title, body, cls='', entry=True, style=''):
    n = len(pages) + 1
    side = 'odd' if n % 2 else 'even'
    if title and entry:
        toc.append((entry if isinstance(entry, str) else title, n))
    head = f'<header><h1>{title}</h1></header>' if title else ''
    pages.append(f'<section class="pg {cls} {side}" id="p{n}" style="{style}">{head}{body}<footer>{n}</footer></section>')


def raw(body, cls):
    pages.append(f'<section class="pg {cls}" id="p{len(pages) + 1}">{body}</section>')


def row(pic, name, text):
    return f'<div class="row"><div>{img(pic)}</div><div><h3>{name}</h3><p>{text}</p></div></div>'


def table(head, rows, num=()):
    h = ''.join(f'<th class="{"n" if i in num else ""}">{c}</th>' for i, c in enumerate(head))
    b = ''.join('<tr>' + ''.join(f'<td class="{"n" if i in num else ""}">{c}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows)
    return f'<table><tr>{h}</tr>{b}</table>'


def controller(cross='CONTROL PAD', title='The controller and its buttons'):
    """a plain drawing of a pad, with a label for every button"""
    ink, body, dark = '#211a2e', '#cfc9bd', '#8d8798'
    lab = []

    def lb(x, y, t, x1, y1, x2, y2, anchor='middle'):
        lab.append(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="#a03c2e" stroke-width="1.5" fill="none"/>'
                   f'<text x="{x}" y="{y}" font-size="9" text-anchor="{anchor}" fill="#1d2c6b">{t}</text>')
    lb(70, 12, 'L', 70, 15, 84, 36); lb(350, 12, 'R', 350, 15, 336, 36)
    lb(60, 192, cross, 72, 182, 96, 122); lb(168, 192, 'SELECT', 168, 182, 186, 118)
    lb(252, 192, 'START', 252, 182, 222, 118)

    def btn(x, y, c, t):
        return (f'<circle cx="{x}" cy="{y}" r="13" fill="{c}" stroke="{ink}" stroke-width="2"/>'
                f'<text x="{x + .6}" y="{y + 4.4}" font-size="10" text-anchor="middle" fill="#fff">{t}</text>')
    return f'''<svg class="pad" viewBox="0 0 420 200" role="img" aria-label="{title}">
<rect x="62" y="30" width="92" height="22" rx="9" fill="{dark}" stroke="{ink}" stroke-width="2"/>
<rect x="266" y="30" width="92" height="22" rx="9" fill="{dark}" stroke="{ink}" stroke-width="2"/>
<rect x="30" y="38" width="360" height="126" rx="62" fill="{body}" stroke="{ink}" stroke-width="2.4"/>
<circle cx="322" cy="101" r="52" fill="#b4adb8" stroke="{ink}" stroke-width="1.6"/>
<path d="M90 73h22v17h17v22h-17v17H90v-17H73V90h17z" fill="#3a3448" stroke="{ink}" stroke-width="2" stroke-linejoin="round"/>
<circle cx="101" cy="101" r="5" fill="#211a2e"/>
<rect x="176" y="104" width="27" height="9" rx="4.5" transform="rotate(-32 189 108)" fill="#4a4458" stroke="{ink}" stroke-width="1.5"/>
<rect x="212" y="104" width="27" height="9" rx="4.5" transform="rotate(-32 225 108)" fill="#4a4458" stroke="{ink}" stroke-width="1.5"/>
{btn(322, 72, '#1d2c6b', 'X')}{btn(293, 101, '#2f6b45', 'Y')}{btn(351, 101, '#a03c2e', 'A')}{btn(322, 130, '#b8801c', 'B')}
{''.join(lab)}</svg>'''


# the bus map's stops: (column, row), in the game's own order (maps.h)
STOPS = list(zip([0, 1, 2, 3, 0, 1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 1, 2, 3, 4],
                 [0] * 4 + [1] * 6 + [2] * 5 + [3] * 5 + [4] * 4))
PLACES = ['Richmond Raceway', 'Bryan Park', 'Lewis Ginter Botanical Garden', 'VCU &amp; Court End', 'Arthur Ashe Boulevard',
          "Scott's Addition", 'Broad Street', 'Jackson Ward', 'Church Hill', 'Chimborazo', 'Carytown', 'The Fan',
          'Capitol Square', 'Shockoe Bottom', "Canal Walk &amp; Brown's Island", 'Texas Beach &amp; Agecroft',
          'Byrd Park &amp; Maymont', 'Hollywood Cemetery', 'Belle Isle', 'Rocketts Landing', 'Pony Pasture',
          'Forest Hill Park', 'Manchester', "Ancarrow's Landing"]


def city_map():
    # assets/map.png is (16, 16) to (500, 420) of the half-size city, where the stops are 80 apart from (56, 56)
    s = ''.join(f'<span style="left:{(56 + 80 * c - 16) / 4.84:.2f}%;top:{(56 + 80 * r - 16) / 4.04:.2f}%">{i + 1}</span>'
                for i, (c, r) in enumerate(STOPS))
    return f'<div class="map">{img("map")}{s}</div>'


def references(keys):
    """page numbers for the @KEYS@ in the text"""
    num = {t: n for t, n in toc}
    for key, t in keys:
        for i in range(len(pages)):
            pages[i] = pages[i].replace(key, f'<a href="#p{num[t]}" style="color:inherit;text-decoration:none">{num[t]}</a>')


def fill_contents(at):
    items = ''.join(f'<li><a href="#p{n}"><span>{t}</span><i></i><span>{n}</span></a></li>' for t, n in toc)
    pages[at] = pages[at].replace('</header>', f'''</header><ul class="toc">{items}</ul>
<div style="position:absolute;left:.4in;right:.4in;bottom:.55in;display:flex;justify-content:space-between;align-items:flex-end">{''.join(img(x, 'width:.36in') for x in ('rat', 'squirrel', 'goose', 'scooter', 'crab', 'bat', 'ghost'))}</div>''', 1)


def build():
    raw(f'''<img class="art" src="assets/cover.png" alt="A hero and a dog face the Church Hill tunnel, where the Richmond Vampire waits">
<div class="logo"><div class="a">RIVER CITY</div><div class="b">QUEST</div><div class="c">The Tunnel Under Church Hill</div></div>
<div class="foot">INSTRUCTION BOOKLET</div>''', 'cover')

    page('Before You Play', f'''
<p><b>Thank you for playing River City Quest!</b> Please read this booklet before you set out. It covers the controls,
the people and places you'll find, and the things waiting in the fog. Keep it handy: there's room at the back for notes.</p>
<div class="tip"><h3>FLASHING LIGHTS</h3><p>This game has flashing images, including a red flash when you're hurt, and
moving patterns. These can trigger seizures in people with photosensitive epilepsy, even if they've never had one. If you or
anyone in your family has had seizures or epilepsy, <b>talk to a doctor before playing</b>.</p>
<p><b>Stop right away and get medical help</b> if you have convulsions, changes in vision, twitching, confusion or loss of awareness.</p>
<p>Sit well back from the screen, play in a well-lit room, and take regular breaks. Don't play when you're tired.</p></div>
<h2>LOOKING AFTER YOUR GAME</h2>
<ul><li>Turn the power <b>off</b> before you put in or take out a cartridge.</li>
<li>Don't turn the power off while the screen is dark between places. The game saves then.</li>
<li>Using a flash cartridge? Follow its instructions for saving, and back up your save file before you install a new version of the game.
Keep the ROM's filename the same, so the cartridge can find your save.</li></ul>
<h2>ABOUT THIS GAME</h2>
<p>River City Quest is a fan-made homebrew game. It isn't made, licensed or endorsed by Nintendo, or by the Richmond
places, teams and businesses that appear in it.</p>''')

    contents = len(pages)
    page('Contents', '', entry=False)

    page('', f'''<img src="assets/story.png" alt="Two red eyes in the dark of the Church Hill tunnel" style="width:5in;margin:-.67in 0 .26in -.4in;border-bottom:.045in solid #f2b134">
<p><b>Richmond, Virginia.</b> The River City, where the James tumbles over the falls.</p>
<p>One autumn night a cold fog rose off the river, and the gas lamps began to go out, block by block.</p>
<p>Deep under Church Hill, in a railroad tunnel sealed since 1925, something woke up.</p>''', 'story')
    toc.append(('The Story', len(pages)))

    page('', f'''<p>You grabbed an old kayak paddle and headed for Capitol Square. Beside the Capitol, the <b>Archivist</b> knew what the
fog meant. Four <b>keystones</b> hold the tunnel's seal shut, and they're scattered across the city:</p>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:9px 12px;margin:13px 0">
{''.join(f'<div style="display:flex;gap:9px;align-items:center;font-size:8.8pt;line-height:1.3">{img(n, "width:.44in")}<div><b style="color:#f2b134">{t}</b><br>{w}</div></div>' for n, t, w in (('granite', 'Granite', 'the Belle Isle quarry'), ('iron', 'Iron', 'the cemetery pyramid'), ('brick', 'Brick', 'the Poe Museum cellar'), ('bronze', 'Bronze', 'the Carillon tower')))}</div>
<div class="q">FIND ALL FOUR.<br>OPEN THE TUNNEL.<br>BRING BACK THE LIGHT.</div>
<p>Along the way you'll meet the people who make this city what it is, and read the stories on its markers. Those stories come
from Richmond's real history. The tunnel really did cave in on October 2, 1925. <b>The thing inside it is a legend.</b></p>
<div style="display:flex;justify-content:space-around;align-items:flex-end;margin-top:20px">{img('lantern', 'width:.5in')}{img('hero_down', 'width:.68in')}{img('dogsit', 'width:.62in')}</div>''', 'story')

    page('Getting Started', f'''
<div class="side"><div>{shot('title', 'Three save slots.')}</div><div><h2>CHOOSE A SLOT</h2>
<p>Press Up or Down on the Control Pad to pick a slot, then press {k('A')} or {k('START')}. An empty slot starts a new game. A used one shows your
name, hearts and time played.</p><p>Press {k('SELECT')} here to switch between <b>English and Spanish</b>. The game remembers your choice.</p></div></div>
<div class="side" style="margin-top:6px"><div>{shot('name', 'Up to eight letters.')}</div><div><h2>ENTER YOUR NAME</h2>
<p>Use the Control Pad to choose a letter. {k('A')} adds it and {k('B')} deletes the last one. Press {k('START')} when you're done. The hero is called
<b>Rory</b> unless you choose another name. Press {k('B')} with no letters left to go back.</p></div></div>
<h2>CONTINUE OR ERASE</h2>
<p>Choose a used slot, press Left or Right to pick an option, then press {k('A')}. <b>CONTINUE</b> picks up from your last save.
<b>ERASE</b> clears the slot for good, but asks you to confirm first. {k('B')} goes back.</p>
<div class="tip"><h3>SAVING IS AUTOMATIC</h3><p>The game saves <b>every time you arrive somewhere new</b>: a neighborhood, building or dungeon room.
Anything you do after that isn't saved until you arrive somewhere else. <b>Before you turn the power off, go through a door or into the next neighborhood, and wait until you can see it.</b></p></div>''')

    page('Controls', f'''{controller()}
{table(['BUTTON', 'WHAT IT DOES'], [
 (k('CONTROL PAD'), 'Walk. Push against a block to slide it. Move around menus.'),
 (k('A'), 'Talk, read, open and choose. With nothing in front of you, <b>swing your paddle</b>. Hold it after a swing, then let go, to spin. Hop off the bike.'),
 (k('B'), 'Use the item you put on B. Go back in menus.'),
 (k('Y'), 'Use the item you put on Y.'),
 (k('X'), 'Open the bus map (outdoors, but not during a challenge).'),
 (k('L') + ' ' + k('R'), 'Switch to the previous or next item for B.'),
 (k('SELECT'), 'Switch to the next item for B, the same as R.'),
 (k('START'), 'Open or close the item menu.')])}
<div class="tip"><h3>READING</h3><p>Press {k('A')} once to show the whole page at once. Then press {k('A')} or {k('B')} to go on.</p></div>
<div class="tip"><h3>CONTROLLER 2</h3><p>A friend can play too, once you have a dog. See page <b>@DOG@</b>.</p></div>''')

    page("The Hero's Moves", f'''
<div class="two"><div>{shot('talking', '', True, 'Talking to the Runner', '256/150', 'bottom')}<h2>TALK AND READ</h2><p>Face a person, sign, marker, statue or mural and press {k('A')}.
Talk to people <b>more than once</b>, because many have more to say. Stories go in your journal.</p></div>
<div>{shot('fight', '', True, 'A fight in the Fan', '256/150', 'center')}<h2>SWING</h2><p>Press {k('A')} to swing your paddle the way you're facing. It knocks foes back and cuts bushes.
Some bushes hide treasure.</p></div></div>
<div class="two" style="margin-top:4px"><div>{shot('spin', '', True, 'The spin attack', '256/150', 'center')}<h2>SPIN ATTACK</h2><p>Swing, but keep holding {k('A')}. After about a second, let go. It hits <b>all around you, twice as hard</b>.</p></div>
<div>{shot('chest', '', True, 'A hidden chest', '256/150', 'bottom')}<h2>OPEN CHESTS</h2><p>Face a chest and press {k('A')}. There's a chest hidden in every neighborhood, so look around.</p></div></div>
<h2>PUSH, UNLOCK, CLIMB</h2>
<p>Keep walking into a <b>push block</b> to move it. Walk into a <b>locked door</b> with a small key to open it. Walk
onto stairs or through a doorway to use it. If a block gets stuck, leave the room and come back.</p>''')

    page('The Game Screen', f'''
<div class="hud" style="width:2.45in;margin:0 auto 6px"><img class="shot" src="shots/menu.png" alt="The game screen, with the item menu open">
<span class="num" style="left:17%;top:8.5%">1</span><span class="num" style="left:48%;top:11.5%">2</span><span class="num" style="left:57.5%;top:11.5%">3</span><span class="num" style="left:85%;top:9%">4</span><span class="num" style="left:77%;top:60%">5</span></div>
{table(['', ''], [
 ('<span class="dot">1</span>', "<b>Hearts.</b> Most hits cost <b>half a heart</b>, but a boss's biggest attacks cost a whole one."),
 ('<span class="dot">2</span>', "<b>Your B item.</b> If you've put an item on Y, it shows to the right."),
 ('<span class="dot">3</span>', '<b>How many are left</b>, if your B item is baseballs or powder kegs.'),
 ('<span class="dot">4</span>', '<b>Coins.</b> You can carry up to 999.'),
 ('<span class="dot">5</span>', "<b>The date</b>, shown in the item menu. See page <b>@CAL@</b>.")]).replace('<tr><th class=""></th><th class=""></th></tr>', '')}
<h2>MORE HEARTS</h2>
<div class="three" style="text-align:center;font-size:8pt;line-height:1.28">
<div>{img('container', 'width:.4in;margin:0 auto 4px')}<b>Heart container</b><br>Adds a heart and refills them all.</div>
<div>{img('piece', 'width:.4in;margin:0 auto 4px')}<b>Heart piece</b><br>Find four to add a heart.</div>
<div>{img('heart', 'width:.3in;margin:.05in auto 4px')}<b>Heart</b><br>Dropped by foes. Refills one heart.</div></div>
<p style="margin-top:7px">You start with <b>3 hearts</b> and can have up to <b>10</b>. Shops and some of the people you help can add hearts too.</p>
<div class="tip"><h3>WHEN THE FOG TAKES YOU</h3><p>If you run out of hearts, you'll wake up with all of them refilled: <b>at the entrance</b> if you were in a dungeon, or otherwise <b>by the fountain in
Capitol Square</b>. You keep your coins and everything you've found.</p></div>''')

    page('The Item Menu', f'''
<div class="side"><div>{shot('menu', 'The item menu.')}</div><div><p>Press {k('START')} to open it, then press Up or Down to choose something. The list scrolls.</p>
<ul><li>{k('A')} puts an item on <b>B</b>, or opens one of the lists below.</li><li>{k('Y')} puts an item on <b>Y</b>.</li><li>{k('START')} or {k('B')} closes it.</li></ul>
<p>If the item is already on the other button, the two swap.</p></div></div>
{table(['LIST', "WHAT'S IN IT"], [
 ('<b>Picnic Basket</b>', 'Your food. Choose some to eat it. (Once you have a basket.)'),
 ('<b>Quest Log</b>', 'Your quests and how far along you are.'),
 ('<b>Journal</b>', "Every story you've found, to read again. There are 66."),
 ('<b>Bus Map</b>', 'Ride to a neighborhood. (Outdoors.)'),
 ('<b>Landmark Cards</b>', 'Your collection of 12 cards.'),
 ('<b>Photo Album</b>', 'Your photos of 30 landmarks. (Once you have the Camera.)'),
 ('<b>Awards</b>', 'All 25 awards, and how to earn each one.')])}
<div class="side r" style="margin-top:10px"><div class="tip" style="margin:0"><h3>NOT SURE WHERE TO GO?</h3><p>Open the <b>Quest Log</b> and choose <b>What next?</b> at the bottom of the list. It tells you the next step in
the story. On the bus map, a blinking <b>!</b> marks the neighborhood to head for.</p></div><div>{shot('quests', 'The Quest Log.')}</div></div>''')

    page('Items', ''.join((
        row('lantern', 'GAS LANTERN', 'The Archivist gives you this in Capitol Square. Use it facing an unlit brazier to light it. Just having it makes your circle of light bigger in the dark.'),
        row('keg', 'BLASTING POWDER', "From the Belle Isle quarry. Put down a keg and <b>stand back</b>, because the blast hurts you too. It clears rubble and cracked walls, cuts bushes and hurts foes. You can carry 10 kegs, or 16 with the Big Satchel."),
        row('hook', 'GRAPPLING HOOK', 'From Tredegar Iron Works. Fire it at an iron post to pull yourself across a pit. It also stuns foes and brings back things you can pick up.'),
        row('bug', 'THE GOLD-BUG', "From the Poe Museum cellar. Throw it and it flies back to you. It stuns small foes and brings back what it touches, even across water."),
        row('can', 'WATERING CAN', 'From the Conservatory. Water a sprout to grow a bridge of vines.'),
        f'''<div class="row"><div><svg viewBox="0 0 16 16" width="33" height="33" shape-rendering="crispEdges" role="img" aria-label="Shield"><path d="M2 1h12v8h-1v2h-1v2h-2v1H9v1H7v-1H6v-1H4v-2H3V9H2z" fill="#211a2e"/><path d="M3 2h10v7h-1v2h-1v1H9v1H7v-1H5v-1H4V9H3z" fill="#6a6880"/><path d="M4 3h4v9H7v-1H5V9H4z" fill="#a4a4b8"/><path d="M7 5h2v4H7zM6 6h4v2H6z" fill="#f2b134"/></svg></div><div><h3>CAST-IRON SHIELD</h3><p>From the Pyramid. It works by itself, with no button to press. Face an enemy shot and it bounces back, unless you're swinging or spinning.</p></div></div>''',
        row('key', 'SMALL KEY', 'Opens a locked door in the dungeon where you found it.'),
        row('carkey', 'CARILLON KEY', 'Opens the Carillon in Byrd Park. The caretaker lost it somewhere across the James.'))) +
        '''<div class="tip"><h3>THE KAYAK</h3><p>You need a kayak to cross the James. Once you have one, just walk into the river to start paddling. It doesn't use a button.
A <b>trade or three</b> will get you one, and somebody in Carytown can start you off.</p></div>''', 'red')

    page('More Items', ''.join((
        row('ball', 'BASEBALLS', "From the Ballplayer in Scott's Addition. Throw one straight ahead. They fly over water, but not through walls. You can carry 30, or 50 with the Big Satchel."),
        row('bottle', 'GINGER BEER', "From the Brewer in the Scott's Addition taproom. Drink it to refill <b>every heart</b>. The Brewer refills the bottle free, and Carytown Goods will for a few coins."),
        row('bike', 'BICYCLE', 'From the Trail Cyclist at Rocketts Landing. It goes faster than walking, but only outdoors. Use the item again or press ' + k('A') + ' to hop off. Getting hurt knocks you off too.'),
        row('shoes', 'RUNNING SHOES', "From a runner in the Fan who's missing a race bib. Dash forward, hitting foes in your way. <b>Nothing can hurt you while you dash.</b>"),
        row('rod', 'FISHING ROD', 'From Carytown Goods. Use it when you face open water. See page <b>@COL@</b>.'),
        row('camera', 'CAMERA', 'From Carytown Goods. Use it near a landmark to add a photo to your album. See page <b>@COL@</b>.'))) +
        f'''<div class="two" style="margin-top:9px">{shot('bike', 'Riding the Bicycle.', True, '', '256/150', 'center')}{shot('dark', 'Light in the dark.', True, '', '256/150', 'center')}</div>
<div class="tip"><h3>REFILLS</h3><p>Once you can carry <b>kegs</b> or <b>baseballs</b>, foes sometimes drop them. Carytown Goods sells both.</p></div>''', 'red')

    page('People to Meet', f'''<p>Everyone has a story. These people can help you, or could use your help. The numbers match the map on the next page.</p>
<div class="people">{''.join(f'<div><div class="face">{img("npc_" + p)}</div><div><h3>{n}</h3><p>{t}</p></div></div>' for p, n, t in (
 ('archivist', 'THE ARCHIVIST', 'Capitol Square (13). Knows about the fog and the keystones. Meet them first.'),
 ('vendor', 'THE MELON VENDOR', 'Carytown (11). Has a watermelon that someone else might want.'),
 ('kayaker', 'THE KAYAKER', 'Belle Isle (19). Has a kayak, and would love a good river map.'),
 ('caretaker', 'THE CARETAKER', 'Byrd Park (17). Dropped the Carillon key while running from the fog.'),
 ('ballplayer', 'THE BALLPLAYER', "Scott's Addition (6). Has baseballs to share."),
 ('runner', 'THE RUNNER', 'The Fan (12). Lost a race bib around Maymont.'),
 ('shelter', 'THE VOLUNTEER', 'Manchester (23). Looking for a home for a good dog.'),
 ('historian', 'RIVER HISTORIAN', "Ancarrow's Landing (24). Wants to rebuild a bateau, an old James River boat."),
 ('curator', 'THE CURATOR', 'Broad Street (7), on Friday nights. Missing three paintings.'),))}</div>
<div class="tip"><h3>LISTEN CLOSELY</h3><p>People often mention where to find things. If you're stuck, talk to everyone nearby, then check the <b>Quest Log</b>.</p></div>''', 'grn')

    page('Around Richmond', f'''<div style="width:3.7in;margin:0 auto">{city_map()}</div>
<p style="margin:6px 0 4px">There are <b>24 neighborhoods</b> to explore. Walk off the edge of one to enter the next. This map follows
the bus map's layout, so the real city isn't laid out quite this way.</p>
<div class="places">{''.join(f'<div><b>{i + 1}</b><span>{n}</span></div>' for i, n in enumerate(PLACES))}</div>''', 'grn')

    page('Getting Around', f'''
<div class="two"><div>{shot('busmap', 'Choose your stop on the bus map.', True, '', '256/160', 'bottom')}</div><div>{shot('ride', 'Enjoy the ride!', True, '', '256/160', 'bottom')}</div></div>
<h2>RIDE THE BUS</h2>
<p>Outdoors, press {k('X')}, or choose <b>Bus Map</b> from the item menu. Choose a stop and press {k('A')}. You can ride to
<b>any neighborhood you've already visited</b>, and it's free. The rest show as "...". Press any button during the ride to skip it.</p>
<h2>WATCH FOR TRAFFIC</h2>
<div class="side r"><p>Cars and the Pulse bus use Broad Street and other busy streets. They'll stop and honk if you step out in front of them, but you
can't walk through them. Step aside and they'll move on.</p>{shot('street', '', True, 'A car stops on Broad Street', '256/150', 'center')}</div>
<h2>DAY, NIGHT AND WEATHER</h2>
<div class="three">{shot('night', 'Night', True, '', '256/170')}{shot('rain', 'Rain', True, '', '256/170')}{shot('snow', 'Snow', True, '', '256/170')}</div>
<p>A whole day takes <b>ten minutes</b>. It starts getting dark at 5 p.m. and is fully dark by 8 p.m. After dark, you can see clearly only near you and other lights, and bats and ghosts come out.
Dungeons, caves and museums are <b>always dark</b>. Rain, fog and snow come and go.</p>''', 'grn')

    page('The Quest', f'''
<p>The numbers match the map on page <b>@MAP@</b>.</p>
{table(['PLACE', 'MAP', 'WHAT TO KNOW'], [
 ('<b>Capitol Square</b>', '13', "Start by finding the Archivist beside the Capitol. You'll need the lantern they give you."),
 ('<b>Belle Isle Quarry</b>', '19', 'Cross the footbridge south of Capitol Square. The quarry workers kept their powder down here.'),
 ('<b>The Pyramid</b>', '18', 'Rubble blocks the door in Hollywood Cemetery. How could you clear it?'),
 ('<b>Poe Museum Cellar</b>', '14', 'Under Shockoe Bottom. Light the way and look for something golden.'),
 ('<b>The Carillon</b>', '17', "The tower in Byrd Park is locked, and the key is across the river. Ask the caretaker first."),
 ('<b>Church Hill Tunnel</b>', '9', 'The tunnel opens once you have all four keystones. Fill your ginger beer bottle first!')])}
<h2>TWO MORE ADVENTURES</h2>
{table(['PLACE', 'MAP', 'WHAT TO KNOW'], [
 ('<b>Tredegar Iron Works</b>', '18', 'In a corner of Hollywood Cemetery. You can finish the story without it, but you can win a useful tool here.'),
 ('<b>The Conservatory</b>', '3', "At Lewis Ginter Botanical Garden, north of Bryan Park. Something smells awful under the dome.")])}
<div class="side" style="margin-top:10px"><div>{shot('dark', 'Every room has a secret.', True)}</div><div class="tip" style="margin:0"><h3>STUCK IN A DUNGEON?</h3><ul>
<li>Beat every foe in the room.</li><li>Light every brazier.</li><li>Push blocks onto switches.</li><li>Look for <b>cracks in the walls</b>.</li><li>Try each of your items.</li></ul></div></div>''', 'red')

    page('Foes', f'''<p>The fog makes everything bolder. <b>Hits</b> is how many ordinary paddle swings it takes to beat each one.</p>''' +
         table(['', 'FOE', 'HITS'], [(img(p, 'width:.4in'), f'<h3 style="font:7.5pt/1.2 RCQ;color:#1d2c6b">{n}</h3>{t}', h) for p, n, t, h in (
             ('rat', 'RAT', 'Scurries around at random. The market is full of them.', 1),
             ('squirrel', 'SQUIRREL', 'Stops to watch you, then leaps. Step aside.', 1),
             ('goose', 'GOOSE', 'Minds its own business until you get close. Then it chases you.', 2),
             ('scooter', 'RUNAWAY SCOOTER', 'A rental scooter gone wild. Fast, with no idea where it\'s going.', 2),
             ('crab', 'CRAB', 'Mostly moves from side to side. Come at it from above or below.', 2),
             ('bat', 'BAT', 'Flutters straight for you, right over walls and water.', 1),
             ('ghost', 'GHOST', "Slow, but it drifts through anything and never stops. Dogs won't chase it.", 2))], (2,)).replace('<table>', '<table class="foes">') +
         f'''<div class="side" style="margin-top:10px"><div>{shot('fight', '', True, 'Fighting in the Fan')}</div><div class="tip" style="margin:0"><h3>FIGHTING TIPS</h3><ul><li>You can't be hurt again for a moment after a hit. Use it to get away.</li>
<li>A spin counts as <b>two</b> hits.</li><li>Foes outdoors come back when you do. In dungeons, cleared rooms stay clear.</li></ul></div></div>''', 'red')

    def boss(p, n, t, cls=''):
        return f'<div class="boss {cls}"><div class="pic">{img(p, "height:.62in;width:auto")}</div><div><h3>{n}</h3><p>{t}</p></div></div>'
    page('Things in the Fog', f'''<p>Big foes guard the city's deepest places. Each one has a weakness.</p><div class="bosses">
{boss('snapper0', 'OLD SNAPPER', "Deep in the quarry. His shell is tough, and his charge hits hard. What happens if he misses you and hits something else?")}
{boss('wraith0', 'THE WRAITH', "Haunts the Pyramid. Paddles pass right through it. Maybe its own magic won't.")}
{boss('raven0', 'THE RAVEN', "It's perched in the Poe cellar. Dodge its feathers, and watch for its dive.")}
{boss('bell0', 'THE BRONZE BELL', "It floats out of reach, then slams down. Strike while it's ringing.")}
{boss('foreman0', 'THE IRON FOREMAN', "A paddle won't dent his armor. Could something pull that chest plate off?")}
{boss('arum0', 'THE TITAN ARUM', "Its skin is too tough for your paddle. It does look thirsty, though.")}
{boss('vampire0', 'THE RICHMOND VAMPIRE', "It waits at Engine 231, deep in the tunnel. It fades in and out, and the more it's hurt, the more desperate it gets. Its touch costs a whole heart.", 'wide')}
</div>''', 'red')

    page('Town and Home', f'''
<div class="two"><div><h2>CARYTOWN GOODS</h2>{table(['ITEM', 'COINS'], [('10 Baseballs', 4), ('Ginger Beer refill', 5), ('4 Powder Kegs', 8), ('Potted Fern', 8), ('Heart Charm', 15), ('Braided Rug', 15), ('Landmark Card Pack', 20), ('Camera', 25), ('Fishing Rod', 30), ('Fish Tank', 30), ('Upright Piano', 40), ('Big Satchel', 60)], (1,))}</div>
<div><h2>THE MARKET</h2>{table(['ITEM', 'COINS'], [('Flour, or sugar', 2), ('Hanover Tomato (summer)', 2), ('Virginia Ham', 3), ('Rainbow Cookie', 3), ('Cupcake', 4), ('Picnic Basket', 10)], (1,))}
<p style="margin:6px 0 0;font-size:8pt;line-height:1.28">Buy the <b>basket</b> first, so you have somewhere to put your food. Some Carytown items need something too, such as a bottle to refill.</p></div></div>
<h2>YOUR ROW HOUSE</h2>
<div class="side"><div>{shot('home', 'Home sweet home.', True, '', '256/190', 'bottom')}</div><div><p>Your home is in <b>the Fan</b>. Press {k('A')} at the:</p><ul><li><b>Bed</b> to rest until morning or evening and refill every heart.</li>
<li><b>Stove</b> to cook (needs the basket).</li><li><b>Table</b> to read your mail.</li><li><b>Shelf</b> to see your trophies.</li></ul></div></div>
{table(['FOOD', 'RECIPE', 'EATING IT'], [
 ('Ham Biscuit', 'Ham + flour', 'Refills 3 hearts'), ('Brunswick Stew', 'Tomato + ham', 'Refills every heart; less damage for a while'),
 ('Cupcake', 'Flour + sugar', 'Refills 1 heart; more speed for a while')])}''', 'grn')

    page('A Dog, and a Friend', f'''
<div class="side"><div style="background:#cfe0c0;border:1.6px solid #211a2e;padding:10px 8px 6px;display:flex;justify-content:space-around;align-items:flex-end">{img('dog1', 'width:.62in')}{img('dogdig', 'width:.62in')}</div>
<div><h2>ADOPT A DOG</h2><p>The <b>Shelter Volunteer in Manchester</b> has a pup who needs a home. Choose a name: <b>Biscuit, James, Peanut or Rosie</b>. You'll need a kayak to get there.</p></div></div>
<p style="margin-top:8px">Your dog follows you and:</p><ul><li>chases and nips small foes (but not ghosts or bosses),</li><li>sniffs out hidden stashes, barking when it finds one,</li><li>sometimes digs up a coin or a heart.</li></ul>
<h2>TWO PLAYERS</h2>
<p>Plug in a second controller. Once you have a dog, press {k('START')} <b>on Controller 2</b> and the second player becomes the dog! Press it again
to have the dog follow you as before. A friend can join or leave at any time while you're exploring.</p>
{table(['BUTTON', 'WHAT THE DOG DOES'], [
 (k('CONTROL PAD'), 'Run around. The dog stays on the same screen as the hero.'),
 (k('A') + ' ' + k('B') + ' ' + k('Y'), "Bite a nearby foe. This doesn't work on bosses."),
 (k('X') + ' ' + k('L') + ' ' + k('R'), "Bark! Small foes nearby freeze for about a second, except ghosts. You'll need a moment before you can bark again."),
 (k('START'), 'Take over the dog, or let it follow again.')])}
<div class="side r" style="margin-top:10px"><div class="tip" style="margin:0"><h3>TEAMWORK</h3><p>The dog <b>can't be hurt</b> and picks up coins and hearts for the hero. Bark to freeze a foe while the hero charges a spin. Each time you turn the power on, press START on Controller 2 to join again.</p></div>
<div style="background:#cfe0c0;border:1.6px solid #211a2e;padding:8px;display:flex;justify-content:space-around;align-items:flex-end">{img('hero_swingside', 'width:.42in')}{img('dog2', 'width:.42in')}{img('rat', 'width:.42in')}</div></div>''', 'grn')

    page('City Pins', f'''
<div style="display:grid;grid-template-columns:.36in 1fr;gap:9px;align-items:center;margin-bottom:5px">{img('bang', 'width:.34in')}<p style="margin:0">A person with a blinking <b>!</b> has a challenge for you. Your first win earns a
<b>city pin</b> and <b>25 coins</b>. After that, each win pays 10 coins. Time and progress show at the top of the screen. Leaving the area ends the challenge, but you can try again.</p></div>
{table(['CHALLENGE', 'WHERE', 'GOAL'], [
 ('Shag Flies', "Scott's Addition", 'Grab the fly balls'), ('Catch the Bus', 'Broad Street', 'Beat the bus to its shelter'),
 ('Lost Taps', 'Jackson Ward', 'Find six shoe taps'), ('Light the Gas Lamps', 'Church Hill', 'Light them all (needs the Lantern)'),
 ('Melon Roundup', 'Carytown', 'Gather the melons'), ('Monument Avenue 10K', 'The Fan', 'Race to the flag'),
 ('History Quiz', 'Capitol Square', 'Answer three questions'), ('Market Rats', 'Shockoe Bottom', 'Clear out eight rats'),
 ('Lost Lures', 'Byrd Park', 'Fetch four lures (needs the Gold-Bug)'), ('Restless Spirits', 'Hollywood Cemetery', 'Lay six ghosts to rest'),
 ('River Cleanup', 'Belle Isle', 'Pick up six pieces of trash'), ('Crab Catch', 'Rocketts Landing', 'Bag six crabs'),
 ('Last Trolley', 'Forest Hill Park', 'Run to the end of the line'), ('Mural Hunt', 'Manchester', 'Find five murals; press A at each')])}
<div class="side r" style="margin-top:10px"><div><div class="tip" style="margin:0"><h3>THE GOLD PADDLE</h3><p>Win <b>all 14 pins</b> to turn your paddle gold. It hits <b>twice as hard</b>!</p></div>
<p style="font-size:8pt;margin:8px 0 0"><b>History Quiz:</b> there's no time limit. Find at least three journal stories first, and read them well!</p></div><div>{shot('pin', 'A new pin!', True)}</div></div>''', 'grn')

    page('Games Around Town', f'''
<div class="two">
<div>{shot('batting', '', True, 'Batting practice', '256/130', 'bottom')}<h2>BATTING PRACTICE</h2><p>Win the Ballplayer's pin, then talk to them in Scott's Addition. You get ten pitches. Press {k('A')} to swing. Home runs pay best.</p></div>
<div>{shot('throws', '', True, 'Free throws', '256/130', 'bottom')}<h2>FREE THROWS</h2><p>At the Siegel Center (VCU). Press {k('A')} when the needle is in the middle. You get ten shots.</p></div>
<div>{shot('derby', '', True, 'The soapbox derby', '256/130', 'bottom')}<h2>THREE RACES</h2><p>Press Left and Right to steer around trouble. Finish fast enough for silver or gold.</p></div>
<div>{shot('pinball', '', True, 'Stone House Pinball', '256/130', 'bottom')}<h2>PINBALL</h2><p>At the arcade in Forest Hill Park. It costs a coin. {k('B')} is the left flipper and {k('A')} is the right. Win back a coin for every 500 points.</p></div></div>
{table(['RACE', 'WHO TO ASK', 'GOLD TIME'], [('Soapbox Derby', 'Derby Kid, Church Hill', 'under 15.5 s'), ('Capital Trail', 'Trail Cyclist, Rocketts Landing*', 'under 21.0 s'), ('Raceway Dash', 'Race Official, Richmond Raceway', 'under 14.5 s')], (2,))}
<p style="margin-top:4px;font-size:8pt">*Once you have the Bicycle.</p>
<p><b>Tennis:</b> talk to the Tennis Coach on Arthur Ashe Boulevard. Press Left and Right to run to the ball, and {k('A')} to hit it. It's over after three misses.
Press {k('START')} to quit any of these games early.</p>''', 'grn')

    page('Collecting', f'''
<div class="side"><div>{shot('fishing', 'Watch the LINE bar!')}</div><div><h2>FISHING</h2><p>Face open water and use the Fishing Rod. <b>Wait for the bite</b>, then quickly press {k('A')}. Too early, and you'll lose it. Tap {k('A')} to reel it in, but ease off when it's <b>running</b>. If the <b>LINE</b> bar fills up, the line snaps. If you're too slow, the fish gets away. {k('B')} stops. There are <b>five kinds</b> of fish. Try different waters, at night and in the rain.</p></div></div>
<div class="side"><div>{shot('camera', 'Say cheese!')}</div><div><h2>PHOTOS</h2><p>Use the Camera near a landmark to add it to your album. There are <b>30</b> to find. If nothing's close enough, the game will tell you.</p>
<h2>LANDMARK CARDS</h2><p>Collect all <b>12</b>. Buy packs at Carytown Goods, and win the rest by beating bosses, fishing and helping people.</p></div></div>
<div class="row" style="border-top:1px dotted #b7a77c"><div>{img('frog')}</div><div><h3>FROGS</h3><p>They come out near water in the rain. Walk into five, then visit the Naturalist in Byrd Park.</p></div></div>
<div class="row"><div>{img('oar')}</div><div><h3>THE BATEAU</h3><p>The river scattered an oar, a pole and a tiller. Find all three and take them to the River Historian at Ancarrow's Landing.</p></div></div>
<div class="row"><div>{img('coin', 'width:.24in')}</div><div><h3>HIDDEN STASHES</h3><p>There are 23, one in almost every neighborhood. Each holds 25 coins. They glint when you get close.</p></div></div>
<div class="row"><div>{img('piece')}</div><div><h3>HEART PIECES</h3><p>There are eight in all. Every four you find add a heart, up to ten.</p></div></div>''', 'grn')

    page('The Calendar', f'''
<p>Richmond has its own calendar. Each month lasts <b>three days</b>, so a year takes about six hours of play. A new game starts on <b>April 1</b>.
A new day starts at 6 a.m. Sleeping in your bed can also move you on to the next day. Press {k('START')} to check the date.</p>
{table(['WHEN', "WHAT'S HAPPENING"], [
 ('<b>March, April</b>', 'It\'s Monument Avenue 10K season in the Fan.'),
 ('<b>May</b>', "Dominion Riverrock on Brown's Island. Talk to the host for a gift of coins."),
 ('<b>June to August</b>', 'The market sells Hanover tomatoes.'),
 ('<b>July</b>', 'The Tomato Farmer in Shockoe Bottom gives away three tomatoes.'),
 ('<b>October</b>', "The Folk Festival on Brown's Island. Talk to the host for a gift of coins."),
 ('<b>December</b>', "The holiday lights are up. It's winter until the end of February, so watch for snow."),
 ('<b>Friday nights</b>', "First Friday! Here, that's <b>every</b> Friday night. The Curator on Broad Street is missing three paintings.")])}
<h2>AWARDS</h2>
<div class="side"><div>{shot('awards', 'Awards, in the item menu.')}</div><div><p>There are <b>25 awards</b> for big moments and unusual feats. When you earn one, its name appears at the bottom of the screen.
In the list, choose an award and press {k('A')} to see how to earn it.</p></div></div>
<div class="tip"><h3>FIREFLIES</h3><p>After dark, fireflies glow on <b>Belle Isle</b> and <b>Texas Beach</b>. See if you can catch ten by walking into them.</p></div>''', 'grn')

    page('After the Fog Lifts', f'''<p>When you've beaten the game, your slot has two new choices. You can also CONTINUE and keep exploring.</p>
<div class="two"><div>{shot('won', '', True, 'The choices for a finished game', '256/150', 'bottom')}<h2>NEW GAME+</h2><p>Choose <b>NG+</b> to start over with your name, landmark cards, fish records and awards. <b>Foes hit harder.</b> Everything else starts fresh, and
<b>replaces the game in that slot</b>.</p></div>
<div>{shot('rush', '', True, 'Old Snapper in the boss rush', '256/150', 'center')}<h2>BOSS RUSH</h2><p>Choose <b>RUSH</b> to fight all seven bosses in a row, against the clock, with ten hearts and plenty of gear. Your best time is saved. Afterward, you go back to your own game, just as you left it.</p></div></div>
<h2>IF SOMETHING GOES WRONG</h2>
{table(['PROBLEM', 'TRY THIS'], [
 ("You don't know where to go", 'Open the Quest Log and choose <b>What next?</b>'),
 ("The bus map won't open", 'Go outdoors, and finish or leave any challenge.'),
 ("A stop won't let you ride there", "Walk there once first."),
 ("B or Y does nothing", 'Press START and choose an item for it. Some items only work in certain places.'),
 ("Controller 2 does nothing", 'Adopt a dog first, then press START on Controller 2.'),
 ("Your saved game is missing", "Flash cartridge? Check that the save file's name matches the game's.")])}''')

    page("Hero's Log", f'''<h2>KEYSTONES AND ADVENTURES</h2><div class="check">{''.join(f'<div>{x}</div>' for x in ('Granite Keystone', 'Iron Keystone', 'Brick Keystone', 'Bronze Keystone', 'Tredegar Iron Works', 'The Conservatory', 'The bateau rebuilt', 'The Church Hill Tunnel'))}</div>
<h2>CITY PINS</h2><div class="check">{''.join(f'<div>{x}</div>' for x in ('Shag Flies', 'Catch the Bus', 'Lost Taps', 'Light the Gas Lamps', 'Melon Roundup', 'Monument Avenue 10K', 'History Quiz', 'Market Rats', 'Lost Lures', 'Restless Spirits', 'River Cleanup', 'Crab Catch', 'Last Trolley', 'Mural Hunt'))}</div>
<h2>FISH</h2><div class="check">{''.join(f'<div>{x}</div>' for x in ('Bluegill', 'Largemouth bass', 'Blue catfish', 'American shad', 'Atlantic sturgeon'))}</div>
<h2>BEST SCORES</h2>
<div class="lines" style="font-size:8pt">{''.join(f'<div style="display:flex;align-items:flex-end;padding-bottom:2px">{x}</div>' for x in ('Soapbox Derby', 'Capital Trail', 'Raceway Dash', 'Pinball', 'Boss Rush'))}</div>''')

    page('Notes', '<div class="lines">' + '<div></div>' * 13 + f'''</div>
<h2>CREDITS</h2><p>Made by <b>doodersrage</b> with Claude, and based on the <i>River City Quest</i> web game.
Built with <b>PVSnesLib</b> by Alekmaul and contributors.</p>
<p>Sound driver: <b>SNESMOD</b> by Mukunda Johnson, ported by KungFuFurby and Alekmaul.
Font: based on <b>Press Start 2P</b> by the Press Start 2P Project Authors (SIL Open Font License 1.1).</p>
<p>Set in Richmond, Virginia. <b>Thanks for playing!</b></p>''', entry='Notes and Credits')

    raw(f'''<div style="position:absolute;inset:0;background:url(assets/cover.png) 50% 0/5in 7in;height:2.88in"></div>
<div style="position:absolute;left:0;right:0;top:2.88in;bottom:0;background:#10153a;border-top:.05in solid #f2b134;padding:.24in .45in">
<div style="font:14pt/1.3 RCQ;color:#f2b134;text-shadow:1.6px 1.6px 0 #a03c2e">THE LAMPS ARE<br>GOING OUT.</div>
<p style="font-size:9.6pt;line-height:1.45;margin:11px 0 14px">Explore 24 neighborhoods. Find four keystones.<br>Face what's under Church Hill.</p>
<div style="display:flex;justify-content:center;gap:15px;margin-bottom:16px">{''.join(img(x, 'width:.42in') for x in ('granite', 'iron', 'brick', 'bronze'))}</div>
<div style="font:7.5pt/1.7 RCQ;color:#fff">1 OR 2 PLAYERS<br>3 SAVE SLOTS<br>ENGLISH / ESPA&Ntilde;OL</div></div>
<div style="position:absolute;left:.45in;right:.45in;bottom:.2in;font-size:7.2pt;line-height:1.35;color:#c9cbe6">A fan-made homebrew game, not made, licensed or endorsed by Nintendo. Super Nintendo is a trademark of Nintendo.</div>'''.replace('ESPA&Ntilde;OL', 'ESPANOL'), 'back')

    references((('@DOG@', 'A Dog, and a Friend'), ('@CAL@', 'The Calendar'), ('@COL@', 'Collecting'), ('@MAP@', 'Around Richmond')))
    fill_contents(contents)


def html(build=build, lang='en', title='River City Quest: Instruction Booklet'):
    build()
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{title}</title>'
            '<link rel="stylesheet" href="style.css"></head><body>' + '\n'.join(pages) + '</body></html>')
