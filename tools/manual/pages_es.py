"""The manual in Spanish (see build.py and pages.py: the same pages, in the same order). The words for things are the
game's own (data/*_es.txt, src/lang_es.h). Where the game shows a name in English (most of the townspeople), that name
is given too. Headings are in sentence case: the pixel font has no capitals with accents."""
from pages import (img, shot, k, page, raw, row, table, controller, city_map, pages, toc, references, fill_contents,
                   PLACES)

TITLE = 'River City Quest: Manual de instrucciones'
PLACES_ES = {'Richmond Raceway': 'Autódromo de Richmond', 'Lewis Ginter Botanical Garden': 'Jardín Botánico Lewis Ginter',
             'VCU &amp; Court End': 'VCU y Court End', 'Arthur Ashe Boulevard': 'Bulevar Arthur Ashe',
             "Canal Walk &amp; Brown's Island": "Canal Walk y Brown's Island",
             'Texas Beach &amp; Agecroft': 'Texas Beach y Agecroft', 'Byrd Park &amp; Maymont': 'Byrd Park y Maymont'}


def build():
    raw('''<img class="art" src="assets/cover.png" alt="El héroe y su perro frente al túnel de Church Hill, donde espera el Vampiro de Richmond">
<div class="logo"><div class="a">RIVER CITY</div><div class="b">QUEST</div><div class="c">The Tunnel Under Church Hill</div></div>
<div class="foot">MANUAL DE INSTRUCCIONES</div>''', 'cover')

    page('Antes de jugar', f'''
<p><b>¡Gracias por jugar a River City Quest!</b> Lee este manual antes de empezar. Explica los controles, la gente y los
lugares que vas a encontrar, y lo que te espera en la niebla. Tenlo a mano: al final hay espacio para tus notas.</p>
<div class="tip"><h3>Luces intermitentes</h3><p>Este juego tiene destellos, como uno rojo cuando te hacen daño, y patrones
en movimiento. Pueden provocar convulsiones a personas con epilepsia fotosensible, aunque nunca hayan tenido una. Si tú o
alguien de tu familia ha tenido convulsiones o epilepsia, <b>consulta a un médico antes de jugar</b>.</p>
<p><b>Deja de jugar de inmediato y busca atención médica</b> si tienes convulsiones, cambios en la vista, espasmos,
confusión o pérdida de conciencia.</p>
<p>Siéntate lejos de la pantalla, juega con buena luz y descansa a menudo. No juegues con sueño.</p></div>
<h2>Cuida tu juego</h2>
<ul><li><b>Apaga</b> la consola antes de poner o quitar un cartucho.</li>
<li>No la apagues con la pantalla oscura entre un lugar y otro: en ese momento se guarda la partida.</li>
<li>¿Usas un cartucho flash? Sigue sus instrucciones para guardar y haz una copia de tu partida antes de instalar una versión
nueva. No cambies el nombre de la ROM, para que el cartucho encuentre tu partida.</li></ul>
<h2>Sobre este juego</h2>
<p>River City Quest es un juego homebrew hecho por fans. No está hecho, autorizado ni respaldado por Nintendo, ni por los
lugares, equipos y negocios de Richmond que aparecen en él.</p>''')

    contents = len(pages)
    page('Contenido', '', entry=False)

    page('', '''<img src="assets/story.png" alt="Dos ojos rojos en la oscuridad del túnel de Church Hill" style="width:5in;margin:-.67in 0 .26in -.4in;border-bottom:.045in solid #f2b134">
<p><b>Richmond, Virginia.</b> La ciudad del río, donde el James cae entre las rocas.</p>
<p>Una noche de otoño, una niebla fría subió del río y los faroles de gas empezaron a apagarse, cuadra por cuadra.</p>
<p>Muy por debajo de Church Hill, en un túnel de tren sellado desde 1925, algo despertó.</p>''', 'story')
    toc.append(('La historia', len(pages)))

    page('', f'''<p>Tomaste un viejo remo de kayak y fuiste a Capitol Square. Junto al Capitolio, la <b>archivista</b> sabía qué
significaba la niebla. Cuatro <b>piedras clave</b> mantienen sellado el túnel, y están repartidas por la ciudad:</p>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:9px 12px;margin:13px 0">
{''.join(f'<div style="display:flex;gap:9px;align-items:center;font-size:8.8pt;line-height:1.3">{img(n, "width:.44in")}<div><b style="color:#f2b134">{t}</b><br>{w}</div></div>' for n, t, w in (('granite', 'Granito', 'la cantera de Belle Isle'), ('iron', 'Hierro', 'la pirámide del cementerio'), ('brick', 'Ladrillo', 'el sótano del Museo Poe'), ('bronze', 'Bronce', 'la torre del Carillón')))}</div>
<div class="q">Encuentra las cuatro.<br>Abre el túnel.<br>Devuelve la luz.</div>
<p>Por el camino conocerás a la gente de la ciudad y leerás las historias de sus placas. Vienen de la historia real de
Richmond. El túnel de verdad se derrumbó el 2 de octubre de 1925. <b>Lo que hay dentro es una leyenda.</b></p>
<div style="display:flex;justify-content:space-around;align-items:flex-end;margin-top:18px">{img('lantern', 'width:.5in')}{img('hero_down', 'width:.68in')}{img('dogsit', 'width:.62in')}</div>''', 'story')

    page('Para empezar', f'''
<div class="side"><div>{shot('title', 'Tres ranuras para guardar.')}</div><div><h2>Elige una ranura</h2>
<p>Pulsa arriba o abajo para elegir una ranura y luego {k('A')} o {k('START')}. Una ranura vacía empieza una partida nueva. Las
demás muestran tu nombre, tus corazones y el tiempo jugado.</p><p>Pulsa {k('SELECT')} para cambiar entre <b>inglés y español</b>. El juego lo recuerda.</p></div></div>
<div class="side" style="margin-top:4px"><div>{shot('name', 'Hasta ocho letras.')}</div><div><h2>Escribe tu nombre</h2>
<p>Elige una letra con la cruceta. {k('A')} la pone y {k('B')} borra la última. Pulsa {k('START')} al terminar. Si no cambias el
nombre, te llamarás <b>Rory</b>. Sin letras, {k('B')} vuelve atrás.</p></div></div>
<h2>Continuar o borrar</h2>
<p>Elige una ranura usada, pulsa izquierda o derecha y luego {k('A')}. <b>CONTINUAR</b> sigue desde donde se guardó.
<b>BORRAR</b> la vacía para siempre, pero antes te pide que lo confirmes. {k('B')} vuelve atrás.</p>
<div class="tip"><h3>Se guarda solo</h3><p>El juego se guarda <b>cada vez que llegas a un lugar nuevo</b>: un barrio, un edificio
o una sala. Lo que hagas después no se guarda hasta que vayas a otro lugar. <b>Antes de apagar, cruza una puerta o pasa al
barrio siguiente, y espera a verlo en pantalla.</b></p></div>''')

    page('Controles', f'''{controller('CRUCETA', 'El mando y sus botones')}
{table(['Botón', 'Qué hace'], [
 (k('CRUCETA'), 'Caminar. Empujar bloques. Moverte por los menús.'),
 (k('A'), 'Hablar, leer, abrir y elegir. Si no hay nada delante, <b>golpear con el remo</b>. Tras un golpe, mantenlo y suéltalo para girar. Bajar de la bici.'),
 (k('B'), 'Usar el objeto de B. Volver en los menús.'),
 (k('Y'), 'Usar el objeto de Y.'),
 (k('X'), 'Abrir el mapa del bus (al aire libre y sin un desafío en marcha).'),
 (k('L') + ' ' + k('R'), 'Cambiar al objeto anterior o siguiente en B.'),
 (k('SELECT'), 'Cambiar al objeto siguiente en B, igual que R.'),
 (k('START'), 'Abrir o cerrar la bolsa.')])}
<div class="tip"><h3>Para leer</h3><p>Pulsa {k('A')} para ver toda la página de una vez. Luego pulsa {k('A')} o {k('B')} para seguir.</p></div>
<div class="tip"><h3>Mando 2</h3><p>Cuando tengas un perro, también puede jugar un amigo. Mira la página <b>@DOG@</b>.</p></div>''')

    page('Qué puedes hacer', f'''
<div class="two"><div>{shot('talking', '', True, 'Hablando con la corredora', '256/150', 'bottom')}<h2>Habla y lee</h2><p>Ponte frente a una persona, un letrero, una placa, una estatua o un mural y pulsa {k('A')}.
Habla <b>más de una vez</b> con la gente. Las historias van a tu diario.</p></div>
<div>{shot('fight', '', True, 'Una pelea en el Fan', '256/150', 'center')}<h2>Golpea</h2><p>Pulsa {k('A')} para golpear con el remo hacia donde miras. Empuja a los enemigos y corta arbustos.
Algunos esconden tesoros.</p></div></div>
<div class="two" style="margin-top:4px"><div>{shot('spin', '', True, 'El ataque giratorio', '256/150', 'center')}<h2>Ataque giratorio</h2><p>Golpea sin soltar {k('A')}. Tras un segundo, suéltalo. Golpea
<b>a tu alrededor y el doble de fuerte</b>.</p></div>
<div>{shot('chest', '', True, 'Un cofre escondido', '256/150', 'bottom')}<h2>Abre cofres</h2><p>Ponte frente a un cofre y pulsa {k('A')}. Hay uno escondido en cada barrio, así que busca bien.</p></div></div>
<h2>Empuja, abre y sube</h2>
<p>Camina contra un <b>bloque</b> para moverlo. Camina contra una <b>puerta cerrada</b> con una llave pequeña para
abrirla. Para usar una escalera o una entrada, pasa por ella. Si un bloque se atasca, sal de la sala y vuelve a entrar.</p>''')

    page('La pantalla', f'''
<div class="hud" style="width:2.3in;margin:0 auto 5px"><img class="shot" src="shots/menu.png" alt="La pantalla del juego, con la bolsa abierta">
<span class="num" style="left:17%;top:8.5%">1</span><span class="num" style="left:48%;top:11.5%">2</span><span class="num" style="left:57.5%;top:11.5%">3</span><span class="num" style="left:85%;top:9%">4</span><span class="num" style="left:77%;top:60%">5</span></div>
{table(['', ''], [
 ('<span class="dot">1</span>', '<b>Corazones.</b> Casi todos los golpes quitan <b>medio corazón</b>. Los peores de los jefes quitan uno.'),
 ('<span class="dot">2</span>', '<b>El objeto de B.</b> El de Y, si lo hay, sale a su derecha.'),
 ('<span class="dot">3</span>', '<b>Cuántos quedan</b>, si en B llevas pelotas o barriles de pólvora.'),
 ('<span class="dot">4</span>', '<b>Monedas.</b> Puedes llevar hasta 999.'),
 ('<span class="dot">5</span>', '<b>La fecha</b>, en la bolsa. Mira la página <b>@CAL@</b>.')]).replace('<tr><th class=""></th><th class=""></th></tr>', '')}
<h2>Más corazones</h2>
<div class="three" style="text-align:center;font-size:8pt;line-height:1.28">
<div>{img('container', 'width:.38in;margin:0 auto 3px')}<b>Contenedor</b><br>Suma un corazón y los llena todos.</div>
<div>{img('piece', 'width:.38in;margin:0 auto 3px')}<b>Trozo</b><br>Junta cuatro para ganar un corazón.</div>
<div>{img('heart', 'width:.28in;margin:.05in auto 4px')}<b>Corazón</b><br>Lo sueltan los enemigos. Llena uno.</div></div>
<p style="margin-top:6px">Empiezas con <b>3 corazones</b> y puedes tener hasta <b>10</b>. También puedes conseguirlos en tiendas
y al ayudar a algunas personas.</p>
<div class="tip"><h3>Si te alcanza la niebla</h3><p>Si te quedas sin corazones, despiertas con todos llenos: <b>en la entrada</b>, si estabas
en una mazmorra, o <b>junto a la fuente de Capitol Square</b>. Conservas tus monedas y todo lo que encontraste.</p></div>''')

    page('La bolsa', f'''
<div class="side"><div>{shot('menu', 'La bolsa.')}</div><div><p>Ábrela con {k('START')} y elige algo con arriba o abajo. La lista se desplaza.</p>
<ul><li>{k('A')} pone un objeto en <b>B</b> o abre una de estas listas.</li><li>{k('Y')} pone un objeto en <b>Y</b>.</li><li>{k('START')} o {k('B')} la cierra.</li></ul>
<p>Si el objeto ya está en el otro botón, los dos se cambian.</p></div></div>
{table(['Lista', 'Qué hay'], [
 ('<b>Cesta de picnic</b>', 'Tu comida. Elige algo para comerlo. (Si tienes la cesta.)'),
 ('<b>Misiones</b>', 'Tus misiones y cuánto llevas hecho.'),
 ('<b>Diario</b>', 'Las historias que has encontrado. Hay 66.'),
 ('<b>Mapa del bus</b>', 'Viaja a otro barrio. (Al aire libre.)'),
 ('<b>Postales</b>', 'Tu colección de 12.'),
 ('<b>Álbum de fotos</b>', 'Tus fotos de 30 lugares. (Si tienes la cámara.)'),
 ('<b>Logros</b>', 'Los 25 logros y cómo conseguirlos.')])}
<div class="side r" style="margin-top:10px"><div class="tip" style="margin:0"><h3>¿Adónde voy?</h3><p>Abre <b>Misiones</b> y elige <b>¿Y ahora?</b> al final de la lista. Te dice el siguiente paso
de la historia. En el mapa del bus, un <b>!</b> que parpadea marca el barrio.</p></div><div>{shot('quests', 'Las misiones.')}</div></div>''')

    page('Objetos', ''.join((
        row('lantern', 'Farol de gas', 'Te lo da la archivista en Capitol Square. Úsalo frente a un brasero apagado para encenderlo. Con solo llevarlo ves mejor en la oscuridad.'),
        row('keg', 'Pólvora', 'De la cantera de Belle Isle. Pon un barril y <b>aléjate</b>, porque la explosión también te hiere. Abre paso entre escombros y paredes agrietadas, corta arbustos y daña enemigos. Llevas 10 barriles, o 16 con la bolsa grande.'),
        row('hook', 'Garfio', 'De la Fundición Tredegar. Lánzalo a un poste de hierro para cruzar un foso. También aturde enemigos y te trae cosas.'),
        row('bug', 'El Escarabajo de Oro', 'Del sótano del Museo Poe. Lánzalo y vuelve a ti. Aturde a los enemigos pequeños y trae lo que toca, incluso por encima del agua.'),
        row('can', 'Regadera', 'Del Invernadero. Riega un brote para que crezca un puente de enredaderas.'),
        '''<div class="row"><div><svg viewBox="0 0 16 16" width="33" height="33" shape-rendering="crispEdges" role="img" aria-label="Escudo"><path d="M2 1h12v8h-1v2h-1v2h-2v1H9v1H7v-1H6v-1H4v-2H3V9H2z" fill="#211a2e"/><path d="M3 2h10v7h-1v2h-1v1H9v1H7v-1H5v-1H4V9H3z" fill="#6a6880"/><path d="M4 3h4v9H7v-1H5V9H4z" fill="#a4a4b8"/><path d="M7 5h2v4H7zM6 6h4v2H6z" fill="#f2b134"/></svg></div><div><h3>Escudo de hierro</h3><p>De la pirámide. Funciona solo, sin botón. Mira hacia un disparo y rebotará, salvo si estás golpeando o girando.</p></div></div>''',
        row('key', 'Llave pequeña', 'Abre una puerta cerrada de la mazmorra donde la encontraste.'),
        row('carkey', 'Llave del Carillón', 'Abre el Carillón de Byrd Park. La cuidadora la perdió al otro lado del James.'))) +
        '''<div class="tip"><h3>El kayak</h3><p>Necesitas un kayak para cruzar el James. Cuando lo tengas, entra en el río y empezarás a remar,
sin usar ningún botón. Lo conseguirás con <b>unos cuantos trueques</b>, y alguien en Carytown puede darte con qué empezar.</p></div>''', 'red')

    page('Más objetos', ''.join((
        row('ball', 'Pelotas de béisbol', "Del beisbolista de Scott's Addition. Lánzalas hacia delante. Pasan sobre el agua, pero no a través de las paredes. Llevas 30, o 50 con la bolsa grande."),
        row('bottle', 'Cerveza de jengibre', "Del cervecero, en el bar de Scott's Addition. Llena <b>todos</b> tus corazones. Él rellena la botella gratis; en la tienda de Carytown cuesta unas monedas."),
        row('bike', 'Bicicleta', 'Del ciclista de Rocketts Landing. Más rápida que caminar, pero solo al aire libre. Úsala otra vez o pulsa ' + k('A') + ' para bajar. También te caes si te hacen daño.'),
        row('shoes', 'Zapatillas', 'De la corredora del Fan que perdió su dorsal. Corres de golpe hacia delante y golpeas a los enemigos. <b>Mientras corres, nada te hace daño.</b>'),
        row('rod', 'Caña de pescar', 'De la tienda de Carytown. Úsala mirando al agua. Mira la página <b>@COL@</b>.'),
        row('camera', 'Cámara', 'De la tienda de Carytown. Úsala cerca de un lugar famoso para añadir su foto al álbum. Mira la página <b>@COL@</b>.'))) +
        f'''<div class="two" style="margin-top:9px">{shot('bike', 'En bicicleta.', True, '', '256/130', 'center')}{shot('dark', 'Luz en la oscuridad.', True, '', '256/130', 'center')}</div>
<div class="tip"><h3>Recargas</h3><p>Si puedes llevar <b>barriles</b> o <b>pelotas</b>, los enemigos a veces los sueltan. También los venden en Carytown.</p></div>''', 'red')

    page('Gente que conocer', f'''<p>Todos tienen una historia. Estas personas pueden ayudarte o necesitan tu ayuda. Entre paréntesis está el nombre que
ves en el juego, y los números son los del mapa de la página siguiente.</p>
<div class="people">{''.join(f'<div><div class="face">{img("npc_" + p)}</div><div><h3>{n}</h3><p>{t}</p></div></div>' for p, n, t in (
 ('archivist', 'La archivista', '(Archivist) Capitol Square, 13. Sabe de la niebla y de las piedras. Habla primero con ella.'),
 ('vendor', 'Venta de sandías', '(Melon Vendor) Carytown, 11. Tiene una sandía que quizá quiera otra persona.'),
 ('kayaker', 'La kayakista', '(Kayaker) Belle Isle, 19. Tiene un kayak y quiere un buen mapa del río.'),
 ('caretaker', 'La cuidadora', '(Carillon Caretaker) Byrd Park, 17. Perdió la llave del Carillón al huir de la niebla.'),
 ('ballplayer', 'El beisbolista', "(Ballplayer) Scott's Addition, 6. Comparte sus pelotas."),
 ('runner', 'La corredora', '(Runner) El Fan, 12. Perdió su dorsal cerca de Maymont.'),
 ('shelter', 'Voluntariado del refugio', '(Shelter Volunteer) Manchester, 23. Busca hogar para un buen perro.'),
 ('historian', 'Historia del río', "(River Historian) Ancarrow's Landing, 24. Quiere reconstruir un bateau, un viejo barco del James."),
 ('curator', 'Galería de arte', '(Curator) Broad Street, 7, los viernes por la noche. Le faltan tres cuadros.'),))}</div>
<div class="tip"><h3>Escucha bien</h3><p>La gente suele decir dónde hay cosas. Si no sabes qué hacer, habla con todos y mira tus <b>misiones</b>.</p></div>''', 'grn')

    page('Por Richmond', f'''<div style="width:3.6in;margin:0 auto">{city_map()}</div>
<p style="margin:6px 0 4px">Hay <b>24 barrios</b> por explorar. Sal por el borde de uno para entrar en el siguiente. Este mapa
sigue el del bus, así que la ciudad real no es exactamente así.</p>
<div class="places">{''.join(f'<div><b>{i + 1}</b><span>{PLACES_ES.get(n, n)}</span></div>' for i, n in enumerate(PLACES))}</div>''', 'grn')

    page('Cómo moverte', f'''
<div class="two"><div>{shot('busmap', 'Elige una parada en el mapa.', True, '', '256/140', 'bottom')}</div><div>{shot('ride', '¡Disfruta del viaje!', True, '', '256/140', 'bottom')}</div></div>
<h2>Toma el bus</h2>
<p>Al aire libre, pulsa {k('X')} o elige <b>Mapa del bus</b> en la bolsa. Elige una parada y pulsa {k('A')}. Puedes ir gratis a
<b>cualquier barrio que ya hayas visitado</b>. Los demás salen como "...". Pulsa un botón para saltarte el viaje.</p>
<h2>Cuidado con el tráfico</h2>
<div class="side r"><p>Por Broad Street y otras calles pasan autos y el bus Pulse. Si te cruzas, frenan y tocan la bocina, pero no
puedes atravesarlos. Apártate y seguirán.</p>{shot('street', '', True, 'Un auto se detiene en Broad Street', '256/130', 'center')}</div>
<h2>Día, noche y tiempo</h2>
<div class="three">{shot('night', 'Noche', True, '', '256/150')}{shot('rain', 'Lluvia', True, '', '256/150')}{shot('snow', 'Nieve', True, '', '256/150')}</div>
<p>Un día dura <b>diez minutos</b>. Empieza a oscurecer a las 5 p.&nbsp;m. y a las 8 ya es de noche. Entonces solo ves bien
cerca de ti y de otras luces, y salen murciélagos y fantasmas. Las mazmorras, cuevas y museos <b>siempre están oscuros</b>.
La lluvia, la niebla y la nieve van y vienen.</p>''', 'grn')

    page('La aventura', f'''
<p>Los números son los del mapa de la página <b>@MAP@</b>.</p>
{table(['Lugar', 'Mapa', 'Qué saber'], [
 ('<b>Capitol Square</b>', '13', 'Primero busca a la archivista, junto al Capitolio. Necesitas el farol que te da.'),
 ('<b>Cantera de Belle Isle</b>', '19', 'Cruza el puente peatonal al sur de Capitol Square. Allí guardaban la pólvora.'),
 ('<b>La pirámide</b>', '18', 'Los escombros tapan la puerta en Hollywood Cemetery. ¿Cómo quitarlos?'),
 ('<b>Sótano del Museo Poe</b>', '14', 'Bajo Shockoe Bottom. Ilumina el camino y busca algo dorado.'),
 ('<b>El Carillón</b>', '17', 'La torre de Byrd Park está cerrada y la llave está al otro lado del río. Pregunta a la cuidadora.'),
 ('<b>Túnel de Church Hill</b>', '9', 'Se abre con las cuatro piedras clave. ¡Antes, llena la botella de cerveza de jengibre!')])}
<h2>Dos aventuras más</h2>
{table(['Lugar', 'Mapa', 'Qué saber'], [
 ('<b>Fundición Tredegar</b>', '18', 'En una esquina de Hollywood Cemetery. No hace falta para la historia, pero hay una herramienta muy útil.'),
 ('<b>El Invernadero</b>', '3', 'En el Jardín Botánico Lewis Ginter, al norte de Bryan Park. Algo huele fatal bajo la cúpula.')])}
<div class="side" style="margin-top:9px"><div>{shot('dark', 'Cada sala tiene su secreto.', True)}</div><div class="tip" style="margin:0"><h3>¿Sin salida?</h3><ul>
<li>Vence a todos los enemigos.</li><li>Enciende los braseros.</li><li>Empuja bloques a los interruptores.</li><li>Busca <b>grietas en las paredes</b>.</li><li>Prueba todos tus objetos.</li></ul></div></div>''', 'red')

    page('Enemigos', '''<p>Con la niebla, todo es más atrevido. <b>Golpes</b> es cuántos golpes normales de remo hacen falta para vencerlos.</p>''' +
         table(['', 'Enemigo', 'Golpes'], [(img(p, 'width:.4in'), f'<h3 style="font:7.5pt/1.2 RCQ;color:#1d2c6b">{n}</h3>{t}', h) for p, n, t, h in (
             ('rat', 'Rata', 'Corre sin rumbo. El mercado está lleno.', 1),
             ('squirrel', 'Ardilla', 'Se para a mirarte y luego salta. Hazte a un lado.', 1),
             ('goose', 'Ganso', 'Va a lo suyo hasta que te acercas. Luego te persigue.', 2),
             ('scooter', 'Patinete sin control', 'Un patinete de alquiler que se ha vuelto loco. Rápido y sin rumbo.', 2),
             ('crab', 'Cangrejo', 'Casi siempre va de lado. Atácalo desde arriba o desde abajo.', 2),
             ('bat', 'Murciélago', 'Vuela hacia ti por encima de paredes y agua.', 1),
             ('ghost', 'Fantasma', 'Lento, pero lo atraviesa todo y nunca para. Los perros no lo persiguen.', 2))], (2,)).replace('<table>', '<table class="foes">') +
         f'''<div class="side" style="margin-top:10px"><div>{shot('fight', '', True, 'Una pelea en el Fan')}</div><div class="tip" style="margin:0"><h3>Consejos</h3><ul><li>Tras un golpe, nada te hace daño por un momento. Aprovecha para alejarte.</li>
<li>Un giro vale por <b>dos</b> golpes.</li><li>Los enemigos de la calle vuelven cuando tú vuelves. En las mazmorras, las salas despejadas siguen así.</li></ul></div></div>''', 'red')

    def boss(p, n, t, cls=''):
        return f'<div class="boss {cls}"><div class="pic">{img(p, "height:.62in;width:auto")}</div><div><h3>{n}</h3><p>{t}</p></div></div>'
    page('En la niebla', f'''<p>Grandes enemigos guardan los lugares más profundos. Cada uno tiene un punto débil.</p><div class="bosses">
{boss('snapper0', 'Viejo Mordedor', 'Al fondo de la cantera. Caparazón duro y embestida fuerte. ¿Y si falla y choca con otra cosa?')}
{boss('wraith0', 'El Espectro', 'Ronda la pirámide. Los remos lo atraviesan. Quizá su propia magia no.')}
{boss('raven0', 'El Cuervo', 'Te espera en el sótano de Poe. Esquiva sus plumas y cuidado cuando baja en picado.')}
{boss('bell0', 'Campana de Bronce', 'Flota en lo alto y cae de golpe. Golpéala mientras suena.')}
{boss('foreman0', 'Capataz de Hierro', 'El remo no le hace ni un rasguño. ¿Algo podría arrancarle la placa del pecho?')}
{boss('arum0', 'El Aro Gigante', 'Su piel es demasiado dura para el remo. Pero parece tener sed.')}
{boss('vampire0', 'Vampiro de Richmond', 'Espera en la locomotora 231, al fondo del túnel. Aparece y desaparece, y cuanto más daño recibe, más desesperado está. Si te toca, te quita un corazón entero.', 'wide')}
</div>''', 'red')

    page('Tiendas y casa', f'''
<div class="two"><div><h2>Carytown</h2>{table(['Artículo', 'Mon.'], [('10 pelotas', 4), ('Rellenar la botella', 5), ('4 barriles', 8), ('Helecho en maceta', 8), ('Amuleto de corazón', 15), ('Alfombra trenzada', 15), ('Sobre de cartas', 20), ('Cámara', 25), ('Caña de pescar', 30), ('Pecera', 30), ('Piano vertical', 40), ('Bolsa grande', 60)], (1,))}</div>
<div><h2>El mercado</h2>{table(['Artículo', 'Mon.'], [('Harina o azúcar', 2), ('Tomate de Hanover (verano)', 2), ('Jamón de Virginia', 3), ('Galleta arcoíris', 3), ('Cupcake', 4), ('Cesta de picnic', 10)], (1,))}
<p style="margin:6px 0 0;font-size:8pt;line-height:1.28">Compra primero la <b>cesta</b>, para tener dónde llevar la comida. En Carytown, algunas cosas
piden tener otra antes, como una botella que rellenar.</p></div></div>
<h2>Tu casa</h2>
<div class="side"><div>{shot('home', 'Hogar, dulce hogar.', True, '', '256/190', 'bottom')}</div><div><p>Está en <b>el Fan</b>. Pulsa {k('A')} frente a:</p><ul><li><b>La cama</b>, para descansar hasta la mañana o la tarde y llenar los corazones.</li>
<li><b>La cocina</b>, para cocinar (con la cesta).</li><li><b>La mesa</b>, para leer tus cartas.</li><li><b>El estante</b>, para ver tus trofeos.</li></ul></div></div>
{table(['Comida', 'Receta', 'Al comerla'], [
 ('Pan con jamón', 'Jamón + harina', 'Llena 3 corazones'), ('Guiso Brunswick', 'Tomate + jamón', 'Los llena todos; menos daño un rato'),
 ('Cupcake', 'Harina + azúcar', 'Llena 1 corazón; más velocidad un rato')])}''', 'grn')

    page('Un perro y un amigo', f'''
<div class="side"><div style="background:#cfe0c0;border:1.6px solid #211a2e;padding:10px 8px 6px;display:flex;justify-content:space-around;align-items:flex-end">{img('dog1', 'width:.62in')}{img('dogdig', 'width:.62in')}</div>
<div><h2>Adopta un perro</h2><p>En <b>Manchester</b>, en el refugio <b>(Shelter Volunteer)</b>, hay un cachorro sin hogar. Elige su nombre: <b>Galleta, James, Peanut o Rosie</b>. Para llegar necesitas el kayak.</p></div></div>
<p style="margin-top:8px">Tu perro te sigue y:</p><ul><li>persigue y muerde a los enemigos pequeños (pero no a los fantasmas ni a los jefes),</li><li>huele los escondites y ladra cuando encuentra uno,</li><li>a veces desentierra una moneda o un corazón.</li></ul>
<h2>Dos jugadores</h2>
<p>Conecta un segundo mando. Cuando tengas un perro, pulsa {k('START')} <b>en el mando 2</b> y el segundo jugador será el perro.
Púlsalo otra vez y el perro volverá a seguirte. Tu amigo puede entrar y salir cuando quiera mientras exploras.</p>
{table(['Botón', 'Qué hace el perro'], [
 (k('CRUCETA'), 'Corre. Siempre está en la misma pantalla que el héroe.'),
 (k('A') + ' ' + k('B') + ' ' + k('Y'), 'Muerde a un enemigo cercano. No sirve con los jefes.'),
 (k('X') + ' ' + k('L') + ' ' + k('R'), 'Ladra. Los enemigos pequeños cercanos se quedan quietos un segundo, menos los fantasmas. Hay que esperar un poco para volver a ladrar.'),
 (k('START'), 'Lleva al perro o deja que te siga.')])}
<div class="side r" style="margin-top:9px"><div class="tip" style="margin:0"><h3>En equipo</h3><p>El perro <b>no sufre daño</b> y recoge monedas y corazones para el héroe. Ladra para parar a un enemigo mientras el héroe prepara un giro. Cada vez que enciendas la consola, pulsa START en el mando 2.</p></div>
<div style="background:#cfe0c0;border:1.6px solid #211a2e;padding:8px;display:flex;justify-content:space-around;align-items:flex-end">{img('hero_swingside', 'width:.42in')}{img('dog2', 'width:.42in')}{img('rat', 'width:.42in')}</div></div>''', 'grn')

    page('Pines de la ciudad', f'''
<div style="display:grid;grid-template-columns:.36in 1fr;gap:9px;align-items:center;margin-bottom:4px">{img('bang', 'width:.34in')}<p style="margin:0">Quien tiene un <b>!</b> que parpadea te propone un desafío. La primera vez que lo ganes recibes un
<b>pin</b> y <b>25 monedas</b>; después, 10 monedas. El tiempo y tu progreso salen arriba. Si te vas del barrio, se acaba, pero puedes repetirlo.</p></div>
{table(['Desafío', 'Dónde', 'Objetivo'], [
 ('Shag Flies', "Scott's Addition", 'Recoge las pelotas'), ('Alcanza el autobús', 'Broad Street', 'Llega antes que el bus'),
 ('Lost Taps', 'Jackson Ward', 'Busca seis chapas de claqué'), ('Enciende los faroles', 'Church Hill', 'Enciéndelos todos (con el farol)'),
 ('Melon Roundup', 'Carytown', 'Recoge las sandías'), ('Monument Avenue 10K', 'El Fan', 'Corre hasta la bandera'),
 ('Richmond History Quiz', 'Capitol Square', 'Responde tres preguntas'), ('Market Rats', 'Shockoe Bottom', 'Vence a ocho ratas'),
 ('Lost Lures', 'Byrd Park', 'Trae cuatro señuelos (con el Escarabajo)'), ('Restless Spirits', 'Hollywood Cemetery', 'Da descanso a seis fantasmas'),
 ('River Cleanup', 'Belle Isle', 'Recoge seis basuras'), ('Crab Catch', 'Rocketts Landing', 'Atrapa seis cangrejos'),
 ('Last Trolley', 'Forest Hill Park', 'Corre hasta el final de la vía'), ('Mural Hunt', 'Manchester', 'Busca cinco murales y pulsa A')])}
<div class="side r" style="margin-top:8px"><div><div class="tip" style="margin:0"><h3>El remo dorado</h3><p>Gana <b>los 14 pines</b> y tu remo será de oro. ¡Golpea <b>el doble de fuerte</b>!</p></div>
<p style="font-size:8pt;margin:7px 0 0">El <b>concurso</b> no tiene límite de tiempo. Antes, encuentra al menos tres historias para tu diario.</p></div><div>{shot('pin', '¡Un pin nuevo!', True, '', '256/140')}</div></div>''', 'grn')

    page('Juegos', f'''
<div class="two">
<div>{shot('batting', '', True, 'Práctica de bateo', '256/115', 'bottom')}<h2>Bateo</h2><p>Gana el pin del beisbolista y habla con él. Son diez lanzamientos. Batea con {k('A')}. Los jonrones dan más.</p></div>
<div>{shot('throws', '', True, 'Tiros libres', '256/115', 'bottom')}<h2>Tiros libres</h2><p>En el Siegel Center (VCU). Pulsa {k('A')} cuando la aguja esté en el centro. Son diez tiros.</p></div>
<div>{shot('derby', '', True, 'El derby', '256/115', 'bottom')}<h2>Tres carreras</h2><p>Gira con izquierda y derecha para esquivar. Llega rápido para ganar plata u oro.</p></div>
<div>{shot('pinball', '', True, 'Pinball', '256/115', 'bottom')}<h2>Pinball</h2><p>En Forest Hill Park, por una moneda. {k('B')} es la aleta izquierda y {k('A')}, la derecha. Ganas una moneda cada 500 puntos.</p></div></div>
{table(['Carrera', 'Con quién', 'Oro'], [('Derby', 'Derby Kid, Church Hill', 'menos de 15,5 s'), ('Capital Trail', 'Trail Cyclist, Rocketts Landing*', 'menos de 21,0 s'), ('Autódromo', 'Comisario, Autódromo de Richmond', 'menos de 14,5 s')], (2,))}
<p style="margin-top:3px;font-size:8pt">*Cuando tengas la bicicleta.</p>
<p><b>Tenis:</b> habla con quien entrena en el Bulevar Arthur Ashe. Corre con izquierda y derecha y golpea con {k('A')}. Acaba con
tres fallos. Pulsa {k('START')} para salir antes de cualquiera de estos juegos.</p>''', 'grn')

    page('Colecciones', f'''
<div class="side"><div>{shot('fishing', '¡Atención a LINEA!')}</div><div><h2>Pesca</h2><p>Mira al agua y usa la caña. <b>Espera a que piquen</b> y pulsa {k('A')} enseguida. Si te adelantas, se escapa. Pulsa
{k('A')} varias veces para recoger, pero más despacio si ves <b>CORRIENDO</b>. Si <b>LINEA</b> se llena, se rompe. Si tardas, el pez se va. {k('B')} para.
Hay <b>cinco peces</b>: prueba otras aguas, de noche y con lluvia.</p></div></div>
<div class="side"><div>{shot('camera', '¡Sonríe!')}</div><div><h2>Fotos</h2><p>Usa la cámara cerca de un lugar famoso para añadirlo al álbum. Hay <b>30</b>. El juego te avisa si no hay ninguno cerca.</p>
<h2>Postales</h2><p>Reúne las <b>12</b>. Compra sobres en Carytown y gana las demás al vencer jefes, pescar y ayudar a la gente.</p></div></div>
<div class="row" style="border-top:1px dotted #b7a77c"><div>{img('frog')}</div><div><h3>Ranas</h3><p>Salen cerca del agua cuando llueve. Toca cinco y visita a la naturalista (Naturalist) de Byrd Park.</p></div></div>
<div class="row"><div>{img('oar')}</div><div><h3>El bateau</h3><p>El río se llevó un remo, una pértiga y un timón. Llévaselos a River Historian en Ancarrow's Landing.</p></div></div>
<div class="row"><div>{img('coin', 'width:.24in')}</div><div><h3>Escondites</h3><p>Hay 23, uno en casi cada barrio, con 25 monedas. Brillan cuando te acercas.</p></div></div>
<div class="row"><div>{img('piece')}</div><div><h3>Trozos de corazón</h3><p>Hay ocho. Cada cuatro suman un corazón, hasta diez.</p></div></div>''', 'grn')

    page('El calendario', f'''
<p>Richmond tiene su propio calendario. Cada mes dura <b>tres días</b>, así que un año son unas seis horas de juego. Empiezas el
<b>1 de abril</b>. El día cambia a las 6 a.&nbsp;m., y a veces al dormir en tu cama. Pulsa {k('START')} para ver la fecha.</p>
{table(['Cuándo', 'Qué pasa'], [
 ('<b>Marzo y abril</b>', 'Temporada del 10K de Monument Avenue en el Fan.'),
 ('<b>Mayo</b>', "Dominion Riverrock en Brown's Island. Te regalan monedas."),
 ('<b>Junio a agosto</b>', 'En el mercado venden tomates de Hanover.'),
 ('<b>Julio</b>', 'En Shockoe Bottom, el granjero de tomates regala tres.'),
 ('<b>Octubre</b>', "Folk Festival en Brown's Island. Te regalan monedas."),
 ('<b>Diciembre</b>', 'Luces de Navidad. El invierno dura hasta el final de febrero: puede nevar.'),
 ('<b>Viernes</b>', '<b>Todos</b> los viernes por la noche es First Friday. En Broad Street, a Curator le faltan tres cuadros.')])}
<h2>Logros</h2>
<div class="side"><div>{shot('awards', 'Los logros, en la bolsa.')}</div><div><p>Hay <b>25 logros</b> por grandes momentos y hazañas curiosas. Cuando ganas uno, su nombre sale abajo en la pantalla.
En la lista, elige uno y pulsa {k('A')} para ver cómo se consigue.</p></div></div>
<div class="tip"><h3>Luciérnagas</h3><p>De noche hay luciérnagas en <b>Belle Isle</b> y <b>Texas Beach</b>. Camina hacia ellas e intenta atrapar diez.</p></div>''', 'grn')

    page('Cuando se va la niebla', f'''<p>Al terminar el juego, tu ranura tiene dos opciones más. También puedes CONTINUAR y seguir explorando.</p>
<div class="two"><div>{shot('won', '', True, 'Las opciones de una partida terminada', '256/130', 'bottom')}<h2>Nueva partida+</h2><p>Elige <b>NP+</b> para empezar de nuevo con tu nombre, tus postales, tus peces y tus logros. <b>Los enemigos golpean más fuerte.</b> Todo lo demás empieza de cero y
<b>reemplaza la partida de esa ranura</b>.</p></div>
<div>{shot('rush', '', True, 'El Viejo Mordedor', '256/130', 'center')}<h2>Jefes seguidos</h2><p>Elige <b>JEFES</b> para luchar contra los siete seguidos, a contrarreloj, con diez corazones y mucho equipo. Se guarda tu mejor tiempo. Después vuelves a tu partida, tal como la dejaste.</p></div></div>
<h2>Si algo va mal</h2>
{table(['Problema', 'Prueba esto'], [
 ('No sabes adónde ir', 'Abre Misiones y elige <b>¿Y ahora?</b>'),
 ('El mapa del bus no se abre', 'Sal al aire libre, y termina o deja el desafío.'),
 ('No puedes ir a una parada', 'Ve allí a pie una vez.'),
 ('B o Y no hace nada', 'Pulsa START y elige un objeto. Algunos solo sirven en ciertos lugares.'),
 ('El mando 2 no hace nada', 'Adopta un perro y pulsa START en el mando 2.'),
 ('Falta tu partida', '¿Cartucho flash? El archivo de la partida debe llamarse igual que el juego.')])}''')

    def checks(*x):
        return '<div class="check">' + ''.join(f'<div>{v}</div>' for v in x) + '</div>'
    page('Diario del héroe', f'''<h2>Piedras y aventuras</h2>{checks('Piedra de granito', 'Piedra de hierro', 'Piedra de ladrillo', 'Piedra de bronce', 'Fundición Tredegar', 'El Invernadero', 'El bateau', 'Túnel de Church Hill')}
<h2>Pines</h2>{checks('Shag Flies', 'Alcanza el autobús', 'Lost Taps', 'Enciende los faroles', 'Melon Roundup', 'Monument Avenue 10K', 'Richmond History Quiz', 'Market Rats', 'Lost Lures', 'Restless Spirits', 'River Cleanup', 'Crab Catch', 'Last Trolley', 'Mural Hunt')}
<h2>Peces</h2>{checks(*FISH)}
<h2>Mejores marcas</h2>
<div class="lines" style="font-size:8pt">{''.join(f'<div style="display:flex;align-items:flex-end;padding-bottom:2px">{x}</div>' for x in ('Derby', 'Capital Trail', 'Autódromo', 'Pinball', 'Jefes seguidos'))}</div>''')

    page('Notas', '<div class="lines">' + '<div></div>' * 13 + '''</div>
<h2>Créditos</h2><p>Hecho por <b>doodersrage</b> con Claude, a partir del juego web <i>River City Quest</i>.
Creado con <b>PVSnesLib</b>, de Alekmaul y colaboradores.</p>
<p>Sonido: <b>SNESMOD</b>, de Mukunda Johnson, adaptado por KungFuFurby y Alekmaul. Letra: basada en <b>Press Start 2P</b>,
de The Press Start 2P Project Authors (SIL Open Font License 1.1).</p>
<p>Ambientado en Richmond, Virginia. <b>¡Gracias por jugar!</b></p>''', entry='Notas y créditos')

    raw(f'''<div style="position:absolute;inset:0;background:url(assets/cover.png) 50% 0/5in 7in;height:2.88in"></div>
<div style="position:absolute;left:0;right:0;top:2.88in;bottom:0;background:#10153a;border-top:.05in solid #f2b134;padding:.24in .4in">
<div style="font:14pt/1.3 RCQ;color:#f2b134;text-shadow:1.6px 1.6px 0 #a03c2e">Los faroles<br>se apagan.</div>
<p style="font-size:9.6pt;line-height:1.45;margin:11px 0 14px">Explora 24 barrios. Encuentra cuatro piedras clave.<br>Descubre qué hay bajo Church Hill.</p>
<div style="display:flex;justify-content:center;gap:15px;margin-bottom:16px">{''.join(img(x, 'width:.42in') for x in ('granite', 'iron', 'brick', 'bronze'))}</div>
<div style="font:7.5pt/1.7 RCQ;color:#fff">1 o 2 jugadores<br>3 ranuras para guardar<br>Inglés y español</div></div>
<div style="position:absolute;left:.45in;right:.45in;bottom:.2in;font-size:7.2pt;line-height:1.35;color:#c9cbe6">Juego homebrew hecho por fans. No está hecho, autorizado ni respaldado por Nintendo. Super Nintendo es una marca de Nintendo.</div>''', 'back')

    references((('@DOG@', 'Un perro y un amigo'), ('@CAL@', 'El calendario'), ('@COL@', 'Colecciones'), ('@MAP@', 'Por Richmond')))
    fill_contents(contents)


FISH = ('Pez sol (bluegill)', 'Lobina negra', 'Bagre azul (blue catfish)', 'Sábalo (American shad)', 'Esturión del Atlántico')
