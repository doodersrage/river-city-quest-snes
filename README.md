# River City Quest for the Super Nintendo

[![build ROM](https://github.com/doodersrage/river-city-quest-snes/actions/workflows/build.yml/badge.svg)](https://github.com/doodersrage/river-city-quest-snes/actions/workflows/build.yml)

![The box: the Richmond Vampire rises over the city as the hero and the dog look on](boxart/front.png)

## About

One autumn night, a cold fog rolls off the James River and Richmond's gas lamps start going out. Something has woken up in
the old railroad tunnel under Church Hill. Grab your kayak paddle, find four keystones, and face the **Richmond Vampire**.

River City Quest is a Zelda-style adventure for the **Super Nintendo**, set in Richmond, Virginia. Explore 24 neighborhoods
with real landmarks, read the stories on their markers, solve seven dungeons and fight seven bosses. There are day and night,
weather, fishing, minigames and 14 neighborhood challenges. A second player can join in as your dog, and you can play in English or Spanish.

A port of [River City Quest](https://github.com/doodersrage/river-city-quest), the Zelda-style adventure set in Richmond, Virginia, to a real SNES ROM.

**Download:** the newest build is always on the [latest release](https://github.com/doodersrage/river-city-quest-snes/releases/tag/latest) as `RiverCityQuest.sfc`.
Open it in any SNES emulator (Snes9x, bsnes, Mesen, RetroArch; Snes9x EX+ on Android), or copy it to a flash cart to play on real hardware.

**Manual:** a 28-page instruction booklet, [to read on screen](manual/RiverCityQuest-Manual.pdf) or
[to print and fold](manual/RiverCityQuest-Manual-Booklet.pdf) (letter paper, both sides, flipped on the short edge, at 100% size).
**En español:** [para leer](manual/RiverCityQuest-Manual-ES.pdf) o [para imprimir y doblar](manual/RiverCityQuest-Manual-ES-Booklet.pdf).
Both are made from the game's own art by `tools/manual/build.py`.

**Box art:** the [front](boxart/front.png), the [back](boxart/back.png), and [all six sides to print](boxart/RiverCityQuest-BoxArt.pdf)
(letter paper, at 100% size; the box is 7 x 5 x 1.125 inches, so measure yours first). It's drawn by `tools/boxart/build.py`.

A fan-made homebrew game, not made, licensed or endorsed by Nintendo, or by the Richmond places, teams and businesses in it.

## Pictures

### Explore Richmond

| | | |
|---|---|---|
| ![The Byrd Theatre in Carytown](screenshots/byrd-theatre.png)<br>The Byrd Theatre in Carytown | ![An old painted sign on Broad Street](screenshots/dry-goods.png)<br>An old painted sign on Broad Street | ![St. John's Church on Church Hill](screenshots/st-johns-church.png)<br>St. John's Church on Church Hill |
| ![The Carillon in Byrd Park](screenshots/carillon.png)<br>The Carillon in Byrd Park | ![The power plant ruins on Belle Isle](screenshots/belle-isle.png)<br>The power plant ruins on Belle Isle | ![The stage on Brown's Island](screenshots/browns-island.png)<br>The stage on Brown's Island |
| ![The Diamond, home of the Flying Squirrels](screenshots/the-diamond.png)<br>The Diamond, home of the Flying Squirrels | ![The Pyramid in Hollywood Cemetery](screenshots/pyramid.png)<br>The Pyramid in Hollywood Cemetery | ![The Pulse bus on Broad Street](screenshots/broad-street.png)<br>The Pulse bus on Broad Street |
| ![Broad Street at night](screenshots/night.png)<br>Broad Street at night | ![Snow at the Capitol](screenshots/snow.png)<br>Snow at the Capitol | ![Rain at the art museum](screenshots/rain.png)<br>Rain at the art museum |

### Dungeons and bosses

| | | |
|---|---|---|
| ![The Iron Foreman](screenshots/iron-foreman.png)<br>The Iron Foreman | ![Old Snapper](screenshots/old-snapper.png)<br>Old Snapper | ![The Raven](screenshots/raven.png)<br>The Raven |
| ![The Bronze Bell](screenshots/bronze-bell.png)<br>The Bronze Bell | ![The Titan Arum in bloom](screenshots/titan-arum.png)<br>The Titan Arum in bloom | ![The Richmond Vampire](screenshots/richmond-vampire.png)<br>The Richmond Vampire |
| ![Sending the Gold-Bug for a key](screenshots/gold-bug.png)<br>Sending the Gold-Bug for a key | ![A vine bridge in the Conservatory](screenshots/vine-bridge.png)<br>A vine bridge in the Conservatory | ![The spin attack](screenshots/spin.png)<br>The spin attack |

### Around town

| | | |
|---|---|---|
| ![The bus map](screenshots/bus-map.png)<br>The bus map | ![The bus ride, in Mode 7](screenshots/bus-ride.png)<br>The bus ride, in Mode 7 | ![Reading a marker](screenshots/reading.png)<br>Reading a marker |
| ![The item menu](screenshots/item-menu.png)<br>The item menu | ![Shopping at Carytown Goods](screenshots/shop.png)<br>Shopping at Carytown Goods | ![Your row house, and your dog](screenshots/row-house.png)<br>Your row house, and your dog |
| ![Fishing in Byrd Park](screenshots/fishing.png)<br>Fishing in Byrd Park | ![Batting practice](screenshots/batting.png)<br>Batting practice | ![Free throws](screenshots/free-throws.png)<br>Free throws |
| ![The soapbox derby](screenshots/soapbox-derby.png)<br>The soapbox derby | ![The Raceway dash](screenshots/raceway.png)<br>The Raceway dash | ![Pinball](screenshots/pinball.png)<br>Pinball |
| ![The title screen](screenshots/title.png)<br>The title screen | ![The title screen in Spanish](screenshots/spanish.png)<br>The title screen in Spanish |   |

## What's in the game

- **The quest:** seven dungeons, seven bosses, four keystones and the Church Hill Tunnel, with gear such as the Grappling Hook, Blasting Powder, the Gold-Bug and a kayak.
- **The city:** 24 neighborhoods and their buildings, townspeople, traffic, and 66 stories from Richmond's history to find.
- **Time and weather:** a ten-minute day, rain, fog and snow, and a calendar with seasons and events.
- **Things to do:** 14 neighborhood challenges, batting, tennis, free throws, pinball, three races, fishing, photos, landmark cards, cooking, a row house to furnish and a dog to adopt.
- **Two players:** once you have a dog, a friend can play as it. Press START on the second controller.
- **SNES features:** a Mode 7 bus ride, see-through weather and lighting, mosaic doors, and bosses drawn on a background layer.
- **After the ending:** New Game+, a boss rush and 25 awards.
- **Saves:** three slots, saved whenever you arrive somewhere new. English and Spanish.

[The manual](manual/RiverCityQuest-Manual.pdf) explains how to play, and [ROADMAP.md](ROADMAP.md) has the technical story and what's next.

**NTSC only.** The game is made for North American (60 Hz) consoles. It hasn't been adapted for or tested on PAL (50 Hz) consoles,
and may not start or run at the right speed on them.

## Testing

Every build is played from start to finish in the snes9x core before it's published (`tools/boottest.py`, driven by `tools/sneslab.py`).
Saves from earlier versions (`tools/saves`) are loaded too, and every position of the push-block puzzles is checked (`tools/blockpuzzles.py`).
Test builds from branches are pre-releases named `dev-<branch>`.

## Building

Needs a built [PVSnesLib](https://github.com/alekmaul/pvsneslib) (CI pins the exact commit in `.github/workflows/build.yml`).

```sh
export PVSNESLIB_HOME=/path/to/pvsneslib
make
```

### Regenerating the art from the web game

The converted data in `data/` is committed, so building does not need this. To refresh it after the web game changes:

```sh
git clone https://github.com/doodersrage/river-city-quest ../river-city-quest
tools/regen.sh ../river-city-quest
```

## License and credits

The **code** is under the [MIT License](LICENSE). The **game's content** isn't: its art, music, story, text, maps, manuals and box art
are all rights reserved. [LICENSE](LICENSE) says what's covered by each.

See [CREDITS.md](CREDITS.md), and [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt) for the font's and libraries' licenses.
