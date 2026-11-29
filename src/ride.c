/* River City Quest (SNES), stage 19: the bus ride. Pick a stop on the bus map and Richmond turns under you in
   Mode 7: the view lifts off and tilts back, follows the streets to your stop, and comes down. Any button skips it.

   Mode 7's map and tiles take the first 32 KB of VRAM, where the neighbourhood's tiles go; enterMap loads those
   again anyway, with the screen off, and calls rideEnd there. The tilt is HDMA: each scanline's scale goes to M7A
   and M7D from a table in ROM (tools/mode7map.py makes one a step of the zoom), so the CPU only moves the centre.
   There's no text layer in Mode 7, so your stop's name is sprites, its letters taken from the game's font. A third
   HDMA channel lays a haze over the distance (by night, darkness). The colours are the time of day's. */
#include <snes.h>
#include "game.h"

/* as in tools/mode7map.py */
#define RIDE_X0 112
#define RIDE_Y0 112
#define RIDE_STEP 160
#define RIDE_YC 150      /* the screen line the centre is on */
#define RIDE_LEVELS 24
#define RIDE_TABLE 451   /* bytes a table */
#define RIDE_SPEED 6
#define RIDE_HAZE 8      /* haze tables, after the zoom's, */
#define RIDE_HAZEB 41    /* and their size */
#define OAM_RIDE 0       /* 4: the bus */
#define OAM_NAME 4       /* up to 30: the name (32 sprites fit on a line) */
#define NAME_MAX 30
#define OBJ_RIDE 32      /* the bus: tiles 32-63, the people's */
#define OBJ_NAME 64      /* the name's letters: from 64, the enemies' (every map loads both again) */

extern char ride_m70, ride_m71, ride_hdm, ride_pal, ridebus_chr, ridebus_pal, ridefont_chr;
extern u8 videoMode;
extern u16 lastPad, padSeen;

#define R8(a) (*(vuint8 *)(a))

u8 m7On;                  /* Mode 7 is on the screen */
static s16 rdX, rdY;      /* the centre, on the map */
static u8 rdLevel, rdBank;
static u16 rdBase, rdTable, rdHaze;
static u8 rdName;         /* how many letters */
static u16 rdHofs, rdVofs;

static u8 rdBankOf(u8 *p) { return ((u8 *)&p)[2]; }
static u16 rdLowOf(u8 *p) { return *((u16 *)&p); }

/* from rcqVBlank, first: the centre, the scroll that puts it on the screen, and this step's table. (Written while
   HDMA is quiet: the Mode 7 registers share one latch.) */
void rideVBlank(void)
{
    R8(0x211F) = rdX & 0xFF;
    R8(0x211F) = rdX >> 8;
    R8(0x2120) = rdY & 0xFF;
    R8(0x2120) = rdY >> 8;
    R8(0x210D) = rdHofs & 0xFF;
    R8(0x210D) = rdHofs >> 8;
    R8(0x210E) = rdVofs & 0xFF;
    R8(0x210E) = rdVofs >> 8;
    R8(0x4322) = rdTable & 0xFF;
    R8(0x4323) = rdTable >> 8;
    R8(0x4332) = rdTable & 0xFF;
    R8(0x4333) = rdTable >> 8;
    R8(0x4362) = rdHaze & 0xFF;
    R8(0x4363) = rdHaze >> 8;
}

/* the bus in the middle: kind 0 right, 1 up, 2 down, 3 left. Left and down are right and up mirrored: each of its
   four sprites is, and they change places. */
static void rideShow(u8 kind)
{
    u16 k = rdLevel, id;
    u8 q, n, flip, at;
    rdTable = rdBase + k * RIDE_TABLE;
    rdHaze = rdBase + RIDE_LEVELS * RIDE_TABLE + (k / 3) * RIDE_HAZEB;   /* (with the tilt) */
    rdHofs = rdX - 128;
    rdVofs = rdY - RIDE_YC;
    flip = kind == 3 ? 1 : 0;
    n = kind == 1 ? 4 : kind == 2 ? 4 : 0;
    at = kind == 3 ? 1 : kind == 2 ? 2 : 0;
    for (q = 0; q < 4; q++)
    {
        sprPut(OAM_RIDE + q, 1, 112 + ((q & 1) << 4), RIDE_YC - 16 + ((q >> 1) << 4), 3, flip, OBJ_RIDE + ((n + (q ^ at)) << 1), 1);
        id = (u16)(OAM_RIDE + q) << 2;
        if (kind == 2) oamMemory[id + 3] |= 0x80;   /* (sprPut writes the byte afresh each time, without this) */
    }
}

/* the bus map's box cuts two names short; there's room for them here */
static const char *rideName(u8 k)
{
    if (k == 2) return "Lewis Ginter Botanical Garden";
    if (k == 14) return "Canal Walk & Brown's Island";
    return owName[k];
}

/* the screen off: the stop's name, centred at the top; each letter gets a tile of its own */
static void rideLabel(u8 k)
{
    const char *s = rideName(k);
    u8 i;
    s16 x;
    u16 g;
    for (rdName = 0; s[rdName]; rdName++)
        if (rdName >= NAME_MAX) break;
    x = 128 - ((u16)rdName << 2);
    for (i = 0; i < rdName; i++)
    {
        g = (u8)s[i] - 32;
        dmaCopyVram((u8 *)&ridefont_chr + (g << 5), VRAM_OBJ_CHR + (OBJ_NAME + i) * 16, 32);
        sprPut(OAM_NAME + i, 0, x, 12, 3, 0, OBJ_NAME + i, 2);
        x += 8;
    }
}

static u8 rideSkip(void)
{
    u16 pad = padsCurrent(0), pressed = (pad | padSeen) & ~lastPad;
    padSeen = 0;
    lastPad = pad;
    return pressed ? 1 : 0;
}

/* from stop a to stop b (bus map numbers). Comes back with the screen on, over b: enterMap fades it out. */
void rideTo(u8 a, u8 b)
{
    u8 k, kind, skip = 0, dark = darkLevel;
    u16 pal;
    s16 tx, ty;
    animStop();
    miniOn = 1;
    for (k = 14; k > 0; k--)
    {
        setBrightness(k);
        WaitForVBlank();
    }
    setBrightness(0);
    flushText();                              /* (the bus map's window off the text layer) */
    for (k = 0; k < 128; k++) sprHide(k);
    WaitForVBlank();                          /* (and its gradient's HDMA off: textVBlank) */
    R8(0x420C) = 0;
    dmaCopyVram(&ride_m70, 0x0000, 16384);
    dmaCopyVram(&ride_m71, 0x2000, 16384);
    pal = dark >= 4 ? 512 : dark ? 256 : 0;   /* night, dusk (or dawn), day */
    dmaCopyCGram((u8 *)&ride_pal + pal, 0, 256);
    dmaCopyVram(&ridebus_chr, VRAM_OBJ_CHR + OBJ_RIDE * 16, 1024);
    dmaCopyCGram(&ridebus_pal, 128 + 16, 64); /* the bus's, then the name's */
    rideLabel(b);
    R8(0x2130) = 0;                           /* no night, weather or windows, only the haze: the fixed colour */
    R8(0x2131) = dark >= 4 ? 0x81 : 0x01;     /* (channel 6 sets it down the screen) added to the map, or by night taken off */
    R8(0x2132) = 0xE0;
    R8(0x212E) = 0;
    R8(0x2105) = 7;
    R8(0x212C) = 0x11;                        /* the map and the sprites */
    R8(0x211A) = 0xC0;                        /* past the map's edges: tile 0, grass */
    R8(0x211C) = 0;                           /* M7B and M7C: no turning */
    R8(0x211C) = 0;
    R8(0x211D) = 0;
    R8(0x211D) = 0;
    rdBase = rdLowOf((u8 *)&ride_hdm);
    rdBank = rdBankOf((u8 *)&ride_hdm);
    R8(0x4320) = 0x02;                        /* channel 2: two bytes a line to M7A */
    R8(0x4321) = 0x1B;
    R8(0x4324) = rdBank;
    R8(0x4330) = 0x02;                        /* channel 3: the same to M7D */
    R8(0x4331) = 0x1E;
    R8(0x4334) = rdBank;
    R8(0x4360) = 0x00;                        /* channel 6: a byte now and then to COLDATA */
    R8(0x4361) = 0x32;
    R8(0x4364) = rdBank;
    rdX = RIDE_X0 + (u16)owCol[a] * RIDE_STEP;
    rdY = RIDE_Y0 + (u16)owRow[a] * RIDE_STEP;
    tx = RIDE_X0 + (u16)owCol[b] * RIDE_STEP;
    ty = RIDE_Y0 + (u16)owRow[b] * RIDE_STEP;
    kind = tx > rdX ? 0 : tx < rdX ? 3 : ty < rdY ? 1 : 2;
    rdLevel = 0;
    rideShow(kind);
    m7On = 1;
    WaitForVBlank();
    R8(0x420C) = 0x4C;
    padSeen = 0;
    /* up */
    for (k = 1; k <= 15; k++)
    {
        setBrightness(k);
        WaitForVBlank();
    }
    for (k = 0; k < RIDE_LEVELS * 2; k++)
    {
        rdLevel = k >> 1;
        rideShow(kind);
        WaitForVBlank();
        if (rideSkip()) { skip = 1; break; }
    }
    /* along the streets: across, then up or down */
    while (!skip)
    {
        if (rdX < tx) { rdX += RIDE_SPEED; if (rdX > tx) rdX = tx; kind = 0; }
        else if (rdX > tx) { rdX -= RIDE_SPEED; if (rdX < tx) rdX = tx; kind = 3; }
        else if (rdY > ty) { rdY -= RIDE_SPEED; if (rdY < ty) rdY = ty; kind = 1; }
        else if (rdY < ty) { rdY += RIDE_SPEED; if (rdY > ty) rdY = ty; kind = 2; }
        else break;
        rideShow(kind);
        WaitForVBlank();
        if (rideSkip()) skip = 1;
    }
    /* and down */
    if (skip) return;
    for (k = RIDE_LEVELS * 2; k > 0; k--)
    {
        rdLevel = (k - 1) >> 1;
        rideShow(kind);
        WaitForVBlank();
        if (rideSkip()) return;
    }
}

/* from enterMap, the screen off: back to the game's own mode (it loads the tiles, the map and the colours next) */
void rideEnd(void)
{
    u8 k;
    R8(0x420C) = 0;
    m7On = 0;
    R8(0x2131) = 0;                           /* (and no haze left behind: lightVBlank sets its own) */
    R8(0x2132) = 0xE0;
    R8(0x2105) = 0x09;                        /* mode 1, BG3 on top */
    R8(0x212C) = videoMode;
    for (k = 0; k < OAM_NAME + NAME_MAX; k++) sprHide(k);
    miniOn = 0;
    lightDirty = 1;
}
