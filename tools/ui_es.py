# stage 15e: Spanish for the ROM's own strings (C literals in src/*.c). The converter writes src/lang_es.h from
# these and from the web game's es.json (exact matches); L() in src/lang.c swaps a literal for its twin.
UI_ES = {
    '    BALLS ': '   PELOTAS ', '   HR ': '   JR ', '   Misses ': '   Fallos ',
    ' HEART': ' VIDA', ' HEARTS': ' VIDAS', ' coin.': ' moneda.', ' coins.': ' monedas.',
    ' hands\nover ': ' te da\n', ' hits,\n': ' hits,\n', ' home runs.\fThe coach slips you\n': ' jonrones.\fEl coach te pasa\n',
    ' left)': ' quedan)', ' medal.\f': '.\f', ' of 10 from the line.\fThe coach tosses you\n': ' de 10 desde la línea.\fEl coach te lanza\n',
    ' of 3': ' de 3', ' of 7.': ' de 7.',
    ' returns before\nthree misses.\fThe coach hands you\n': ' devoluciones antes\nde tres fallos.\fEl coach te da\n',
    "!\nThat's a ": '!\nEs una medalla de ', '!\nYour best: ': '!\nTu récord: ',
    '- NEW GAME -': '- NUEVA PARTIDA -', '.\fThe machine spits out\n': '.\fLa máquina suelta\n',
    '/10   Hits ': '/10   Hits ', '/10   Made ': '/10   Dentro ',
    'A BOX LUNCH': 'UN ALMUERZO', 'A: ADD   B: DELETE': 'A: PONER   B: BORRAR', 'A: BUY   B: LEAVE': 'A: COMPRAR   B: SALIR',
    'A: CHOOSE A SLOT': 'A: ELIGE UNA RANURA', 'A: SLOT   SELECT: ESPANOL': 'A: RANURA   SELECT: ENGLISH', 'A: READ   B: BACK': 'A: LEER   B: VOLVER',
    'A: SET ON B   Y: SET ON Y': 'A: PONER EN B  Y: EN Y', 'A: shoot   START: quit': 'A: tirar   START: salir',
    'A: swing   START: quit': 'A: batear   START: salir', 'AWARD: ': 'LOGRO: ', 'AWARDS': 'LOGROS', 'Awards': 'Logros',
    'PLAYER 2 IS THE DOG!': 'EL JUGADOR 2 ES EL PERRO!', 'THE DOG FOLLOWS YOU AGAIN.': 'EL PERRO TE SIGUE OTRA VEZ.',
    'Ada and the Fog': 'Ada y la Niebla', 'All seven, in ': 'Las siete, en ', 'B: left flipper  A: right': 'B: aleta izq.  A: derecha',
    'B: stop': 'B: parar', 'BACK': 'VOLVER', 'BISCUIT': 'GALLETA', 'BISCUIT is yours! ...': 'GALLETA es tuyo! ...',
    'BITE! Press A!': '¡PICA! ¡Pulsa A!', 'BOX LUNCH': 'ALMUERZO', 'BRUNSWICK STEW': 'GUISO BRUNSWICK', 'Ball ': 'Bola ',
    'Boss Rush': 'Jefes seguidos', 'Bus Map': 'Mapa del bus', 'CONTINUE': 'CONTINUAR', 'CUPCAKE': 'CUPCAKE',
    'Count frogs in rain': 'Ranas bajo la lluvia', 'DEL': 'BOR', 'EMPTY': 'VACIA', 'ERASE IT?  ': '¿BORRAR?  ', 'ERASE': 'BORRAR',
    'EVENING': 'TARDE', 'FIRST FRIDAY! GALLERIES OPEN LATE.': 'PRIMER VIERNES! GALERIAS ABIERTAS.', 'FISH': 'PECES',
    'FULL': 'LLENO', 'Find the keystones': 'Encuentra las piedras', 'Finished in ': 'Terminado en ', 'Fishing': 'Pesca',
    'Foul, too late': 'Foul, demasiado tarde', 'HAM BISCUIT': 'PAN CON JAMON', 'HANOVER TOMATOES ARE IN!': 'LLEGAN LOS TOMATES HANOVER!',
    'HOLIDAY LIGHTS ARE UP!': 'LUCES DE NAVIDAD!', 'Heart pieces': 'Trozos de corazón', 'Hidden stashes': 'Escondites',
    "IT'S DOMINION RIVERROCK!": 'ES DOMINION RIVERROCK!', 'JOURNAL': 'DIARIO', 'Journal': 'Diario',
    'LANDMARK CARDS': 'POSTALES', 'Landmark Cards': 'Postales', 'Landmark cards': 'Postales', "LET'S GO!": 'VAMOS!',
    "LET'S PLAY!": 'A JUGAR!', 'LINE': 'LINEA', 'MONUMENT AVENUE 10K SEASON!': 'TEMPORADA DEL 10K!', 'MORNING': 'MAÑANA',
    'Missed! (': 'Fallo! (', 'NEW GAME+: FOES HIT HARDER.': 'NUEVA+: GOLPEAN MAS FUERTE.', 'NG+': 'NP+', 'NOT NOW': 'AHORA NO',
    'Neighborhood pins': 'Pines de barrio', 'New photo! (': 'Foto nueva! (', 'New photo: (n/30)': 'Foto nueva: (n/30)',
    'Not taken yet.': 'Aún no tomada.', 'OK': 'OK', 'PHOTOS ': 'FOTOS ', 'PICNIC BASKET': 'CESTA DE PICNIC',
    'PLAY (1 COIN)': 'JUGAR (1 MONEDA)', 'Photo Album': 'Álbum de fotos', 'Photo album': 'Álbum de fotos', 'Pitch ': 'Lanz. ',
    'QUEST LOG': 'MISIONES', 'Quest Log': 'Misiones', 'RAINBOW COOKIE': 'GALLETA ARCOIRIS', 'RUNNING!': 'CORRIENDO!', 'RUSH': 'JEFES',
    'Retook it. (': 'Repetida. (', 'Return ': 'Devuelve ', 'Return the race bib': 'Devuelve el dorsal', 'Returns ': 'Devol. ',
    'River Map': 'Mapa del río', 'SCORE ': 'PUNTOS ', 'SOLD OUT': 'AGOTADO', 'START: DONE': 'START: LISTO', 'Sheet Music': 'Partitura',
    'Shot ': 'Tiro ', 'Starring ': 'Con ', 'Starring RORY': 'Con RORY', 'Stone House Pinball': 'Pinball de Stone House',
    'Tap A to reel': 'Pulsa A para recoger', 'Ten pitches: ': 'Diez lanzamientos: ', 'THE FOLK FESTIVAL IS ON!': 'ES EL FOLK FESTIVAL!',
    'The fog takes you.\nBoss rush over: you beat ': 'La niebla te alcanza.\nSe acabó: venciste a ',
    'Trade for a kayak': 'Trueque: kayak', 'Unseal the tunnel': 'Abre el túnel', 'Use the camera near it.': 'Usa la cámara cerca.',
    'WALK AWAY': 'IRSE', 'WHAT SHOULD YOU COOK?': '¿QUE COCINAS?', 'Waiting for a bite...': 'Esperando que piquen...',
    'Watermelon': 'Sandía', 'What next?': '¿Y ahora?', 'YES': 'SI', '\nA new best time!': '\n¡Nuevo récord!',
    '\nArthur Ashe would be proud.': '\nArthur Ashe estaría orgulloso.', "\nThat's Havoc!": '\n¡Eso es Havoc!', '\nYour best yet!': '\n¡Tu mejor marca!',
    'bronze': 'bronce', 'done': 'hecho', 'gold': 'oro', 'let go to spin': 'suelta para girar', 'more': 'más', 'silver': 'plata',
    'Batting Practice': 'Práctica de bateo',
    # the calendar
    'JAN': 'ENE', 'FEB': 'FEB', 'MAR': 'MAR', 'APR': 'ABR', 'MAY': 'MAY', 'JUN': 'JUN', 'JUL': 'JUL', 'AUG': 'AGO', 'SEP': 'SEP',
    'OCT': 'OCT', 'NOV': 'NOV', 'DEC': 'DIC', 'SUN': 'DOM', 'MON': 'LUN', 'TUE': 'MAR', 'WED': 'MIE', 'THU': 'JUE', 'FRI': 'VIE', 'SAT': 'SAB',
}
# kept as they are (names, the dog's names, numbers)
UI_KEEP = {'JAMES', 'PEANUT', 'RORY', 'ROSIE', 'FRI MAY 2', 'CUPCAKE', 'OK', '/10   Hits ', ' hits,\n'}

# the ROM's own system texts (tools/snesconv.py sys_texts) that the web game doesn't have
SYS_ES = {
    'The tunnel mouth is sealed. Four hollows in the stone wait for keystones.': 'La boca del túnel está sellada. Cuatro huecos en la piedra esperan las piedras clave.',
    "The way in is dark. This part of Richmond isn't open yet in the SNES version.": 'La entrada está a oscuras. Esta parte de Richmond aún no está abierta en la versión de SNES.',
    "You don't have enough coins.": 'No tienes suficientes monedas.',
    'Sold out.': 'Agotado.', "You can't buy that yet.": 'Aún no puedes comprar eso.',
    "You can't carry any more of that.": 'No puedes llevar más de eso.',
    "Time's up!": '¡Se acabó el tiempo!', 'Go!': '¡Ya!', 'You need a coin.': 'Necesitas una moneda.',
    'Which journal story is this from?': '¿De qué historia del diario es esto?',
    'Not found yet.': 'Aún no encontrada.', 'It got away.': 'Se escapó.',
    'Snap! The line broke.': '¡Crac! Se rompió el sedal.',
    'Nice shot! Find a landmark to fill your album.': '¡Buena foto! Busca un monumento para llenar tu álbum.',
    'Find at least three stories for your journal first, from markers, statues and people. Then come back!':
        'Primero encuentra al menos tres historias para tu diario, en placas, estatuas y gente. ¡Luego vuelve!',
    'Out of blasting powder.': 'No queda pólvora.', 'Out of baseballs.': 'No quedan pelotas.',
    'Save the bike for outdoors.': 'Guarda la bici para la calle.', 'Ahh. Every heart refilled.': 'Ahh. Todos los corazones llenos.',
    'The bottle is empty. The brewer refills it.': 'La botella está vacía. El cervecero la rellena.',
    'The Gold-Bug brought back a small key!': '¡El Escarabajo de Oro trajo una llave pequeña!',
    'It bursts into a swarm of bats!': '¡Estalla en un enjambre de murciélagos!',
    'Engine 231 groans. The thing is desperate!': 'La locomotora 231 gime. ¡La criatura está desesperada!',
    'Bring it to the Carillon in Byrd Park.': 'Llévala al Carillón de Byrd Park.',
    'You found the Carillon Key!': '¡Encontraste la llave del Carillón!',
    'A heart charm! Your hearts grew by one.': '¡Un amuleto de corazón! Tus corazones aumentaron en uno.',
    'Tour Guide': 'Guía', 'Keystone': 'Piedra clave', 'Treasure': 'Tesoro', 'Race Bib': 'Dorsal',
}
for n in range(1, 4):
    SYS_ES[f'A heart piece! ({n} of 4) Find four to grow a heart.'] = f'¡Un trozo de corazón! ({n} de 4) Junta cuatro para ganar un corazón.'
SYS_ES['A heart piece! That makes four. Your hearts grew by one.'] = '¡Un trozo de corazón! Ya son cuatro. Tus corazones aumentaron en uno.'
for n in range(3):
    SYS_ES[f'{n} out of 3. Brush up on your journal and try again!'] = f'{n} de 3. ¡Repasa tu diario e inténtalo otra vez!'
WHO_ES = {'ballplayer': 'el beisbolista', 'commuter': 'la viajera', 'tap dancer': 'el bailarín de claqué', 'lamplighter': 'el farolero',
          'melon vendor': 'la vendedora de melones', 'runner': 'la corredora', 'tour guide': 'la guía', 'market vendor': 'el vendedor del mercado',
          'fisher': 'la pescadora', 'night watchman': 'el sereno', 'river volunteer': 'la voluntaria del río', 'crabber': 'el cangrejero',
          'old conductor': 'el viejo conductor', 'mural painter': 'la muralista'}
for who, es in WHO_ES.items():
    SYS_ES[f'Talk to the {who} to try again.'] = f'Habla con {es} para intentarlo otra vez.'

AWARD_ES = {'First Light': ('Primera luz', 'Consigue el farol de gas'), 'Keystone Keeper': ('Guardián de piedras', 'Encuentra las cuatro piedras clave'),
            'Fog Lifter': ('Adiós a la niebla', 'Vence a la criatura del túnel'), 'Iron Will': ('Voluntad de hierro', 'Vence al Capataz de Hierro'),
            'Green Thumb': ('Mano verde', 'Vence al Titan Arum'), 'City Pinned': ('Ciudad con pines', 'Gana los 14 pines de barrio'),
            'Local Historian': ('Historiador local', 'Llena todo el diario'), 'Card Shark': ('Coleccionista', 'Reúne las 12 postales'),
            'Angler': ('Pescador', 'Pesca las cinco clases de peces'), 'Boat Builder': ('Constructor', 'Reconstruye el bateau'),
            'Frog Counter': ('Cuenta ranas', 'Termina el conteo de ranas'), 'Whole Heart': ('Corazón entero', 'Encuentra los ocho trozos de corazón'),
            'Night Watch': ('Guardia nocturna', 'Vence a 25 enemigos de noche'), 'Deep Pockets': ('Bolsillos llenos', 'Lleva 999 monedas'),
            'Speedrunner': ('Velocista', 'Termina el juego en menos de una hora'), 'Again!': ('¡Otra vez!', 'Termina Nueva Partida+'),
            'Secret Keeper': ('Guarda secretos', 'Encuentra todos los escondites'), 'Slugger': ('Bateador', 'Batea 3 jonrones en una ronda'),
            'Pinball Wizard': ('Mago del pinball', 'Haz 8.000 puntos en el pinball'), 'Derby Champ': ('Campeón del derby', 'Gana oro en el derby'),
            'Good Dog': ('Buen perro', 'Adopta un perro del refugio'), 'Shutterbug': ('Fotógrafo', 'Fotografía cada monumento'),
            'Home Cook': ('Cocinero', 'Cocina las tres recetas'), 'Trail Blazer': ('Pionero', 'Gana oro en el Capital Trail'),
            'Art Walk': ('Paseo del arte', 'Encuentra los cuadros de la curadora')}
for en, (es, desc) in AWARD_ES.items():
    UI_ES[en.upper()] = es.upper()
FOOD_ES = {'Ham Biscuit': 'Pan con jamón', 'Brunswick Stew': 'Guiso Brunswick', 'Carytown Cupcake': 'Cupcake de Carytown'}
SYS_ES.update({
    'Award': 'Logro', 'Hidden Stash': 'Escondite', 'A hidden stash! 25 coins.': '¡Un escondite! 25 monedas.',
    'The basket is empty. Buy food at the 17th Street Market or cook at home.': 'La cesta está vacía. Compra comida en el 17th Street Market o cocina en casa.',
    'Mmm. Carytown Cupcake! One heart back, and a spring in your step.': 'Mmm. ¡Cupcake de Carytown! Un corazón más, y el paso ligero.',
    'Mmm. Ham Biscuit! Three hearts back.': 'Mmm. ¡Pan con jamón! Tres corazones más.',
    'Mmm. Brunswick Stew! Every heart back, and it toughens you up for a while.': 'Mmm. ¡Guiso Brunswick! Todos los corazones, y te endurece un rato.',
    'Stove': 'Cocina', 'Your Bed': 'Tu cama', 'The stove is warm.': 'La cocina está caliente.',
    'Recipes: ham + flour = Ham Biscuit. Tomato + ham = Brunswick Stew. Flour + sugar = Cupcake.':
        'Recetas: jamón + harina = Pan con jamón. Tomate + jamón = Guiso Brunswick. Harina + azúcar = Cupcake.',
    "You'll want a picnic basket to carry what you cook. The 17th Street Market sells them.":
        'Necesitas una cesta de picnic para llevar lo que cocines. Las venden en el 17th Street Market.',
    'You wake up rested. Hearts full.': 'Despiertas descansado. Corazones llenos.',
    "You've done everything the story asks. Explore, find secrets, and collect it all!": 'Has hecho todo lo que pide la historia. ¡Explora, busca secretos y consíguelo todo!',
    'A Painting': 'Un cuadro', "One of the curator's missing paintings!": '¡Uno de los cuadros perdidos de la curadora!',
    'Move with the control pad.': 'Muévete con la cruceta.',
    'Walk up to the archivist beside the Capitol and press A to talk.': 'Acércate al archivero junto al Capitolio y pulsa A para hablar.',
    'Press A away from people to swing your paddle. Hold it, then let go, to spin.': 'Pulsa A lejos de la gente para usar el remo. Mantén y suelta para girar.',
    'Press B to use the item on B. Right now that is your lantern.': 'Pulsa B para usar el objeto de B. Ahora es tu farol.',
    'Press START for your items, the quest log, your journal and the bus map.': 'Pulsa START para tus objetos, las misiones, tu diario y el mapa del bus.',
    "In the quest log, 'What next?' tells you where the story goes. On the bus map, the ! marks it.": "En las misiones, '¿Y ahora?' te dice adónde va la historia. En el mapa del bus, la ! lo marca.",
})
for k in range(6): SYS_ES[f'Tip {k + 1}/6'] = f'Consejo {k + 1}/6'
for en, es in FOOD_ES.items(): SYS_ES[f'You cooked a {en}! Into the picnic basket it goes.'] = f'¡Cocinaste {es}! A la cesta de picnic.'

UI_ES.update({'Find the Carillon key': 'Llave del Carillón', 'Mini-game medals': 'Medallas de juegos', 'Tredegar Iron Works': 'Fundición Tredegar'})
SYS_ES['What next?'] = '¿Y ahora?'
# stage 24: the bosses' names, on the banner as they come in
UI_ES.update({'THE IRON FOREMAN': 'EL CAPATAZ DE HIERRO', 'OLD SNAPPER': 'EL VIEJO MORDEDOR', 'THE WRAITH': 'EL ESPECTRO', 'THE RAVEN': 'EL CUERVO', 'THE BRONZE BELL': 'LA CAMPANA DE BRONCE', 'THE TITAN ARUM': 'EL ARO GIGANTE', 'THE RICHMOND VAMPIRE': 'EL VAMPIRO DE RICHMOND'})
