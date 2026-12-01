/* River City Quest (SNES), stage 23: the Byrd Park Pump House. A valve fills and drains the Pump Hall's basin
   (the room itself is made by tools/extrarooms.py).

   The water is BG2, seen only through colour math: it's on the sub screen and added, halved, to BG1. Where BG2 has
   nothing the PPU adds its fixed colour (black) and doesn't halve, so the rest of the room stays as it is; sprites
   aren't blended, so the hero on the raft stays dry. BG2's map is 256 px wide, the basin's width, and repeats: a
   window hides it outside the basin. (This room is always lit, so the light circles don't need the window.) It
   repeats every 256 px down the room too, so HDMA 1 has the sub screen on only for the basin's lines.

   The ripples are HDMA 6, a scroll of BG2 of its own for each line. The pattern repeats every 32 lines, so its
   table is indirect: seven entries that all point at the same 32 values. Two sets, so the CPU never writes the one
   HDMA is reading.

   The fill draws the map a row (8 px) at a time, from the south, with foam on its edge. */
#include <snes.h>
#include "game.h"
#include "extrarooms.h"

extern char water_chr, water_pal;
extern u16 sFree[], stFreeTop, scrX, scrY, upN, wrN;
extern u8 hdmaLight, hdmaText, colRam[];
void streamCell(u8 cx, u8 cy, u16 meta);

#define R8(a) (*(vuint8 *)(a))
#define VRAM_BG2_MAP 0x5C00
#define ROOM_WATER 32          /* roomFlags: the water's high */
#define WATER_ROWS (BASIN_H * 4)
#define FILL_STEP 3            /* frames a row */
#define CELL_OPEN 0
#define CELL_SOLID 1
#define CELL_WATER 12

u8 waterOn;                    /* this room has the water (BG2, the sub screen, HDMA 6) */
u8 waterBusy;                  /* 1 filling, 2 draining: the hero waits */
u8 waterN;                     /* rows of water, from the south */
u8 hdmaWater;                  /* its bit of the HDMA mask */
static u8 waterT, ripPh, ripSet, ripReady, rowPend, rowAt;
static u16 waterSlot[WATER_TILES];
static u16 rowBuf[32];
static u16 ripA[32], ripB[32]; /* 32 lines' scroll */
static u8 ripTabA[22], ripTabB[22];
static u8 clipA[16], clipB[16];  /* which lines have the sub screen */
static u8 *clipP;
static u16 shX, shY, ripAddr, clipAddr;

static const s8 ripple[32] = {0, 0, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 1, 1, 0, 0, 0, 0, -1, -1, -2, -2, -2, -2, -2, -2, -2, -2, -1, -1, 0, 0};

/* a row of BG2's map: water, foam on the moving edge, or nothing (and nothing over the raft, in any row) */
static void waterRow(u8 r)
{
    u8 c, kind = 0;
    u16 t;
    if (r + waterN >= WATER_ROWS) kind = 1;
    if (kind)
        if (waterBusy)
            if (r + waterN == WATER_ROWS) kind = 2;
    for (c = 0; c < 32; c++)
    {
        t = 0;
        if (kind == 1) t = waterSlot[((r & 3) << 2) + (c & 3)] | (7 << 10);
        if (kind == 2) t = waterSlot[16] | (7 << 10);
        if ((c >> 2) == RAFT_X - BASIN_X) t = 0;
        rowBuf[c] = t;
    }
}

static void cellTo(u8 x, u8 y, u8 c)
{
    colRam[y * COL_STRIDE + x] = c;
}

/* the basin: water to keep out of, or its dry floor (the raft's column is always open) */
static void basinCells(u8 wet)
{
    u8 x, y, c = wet ? CELL_WATER : CELL_OPEN;
    for (y = BASIN_Y; y < BASIN_Y + BASIN_H; y++)
        for (x = BASIN_X; x < BASIN_X + BASIN_W; x++)
            if (x != RAFT_X) cellTo(x, y, c);
    if (!wet) cellTo(basinPlate[0], basinPlate[1], CELL_SOLID);
}

/* the raft up at the docks with the gates open, or down on the floor with them shut; and the valve's wheel */
static void raftCells(u8 up)
{
    u8 k;
    for (k = 0; k < BASIN_H; k++) streamCell(RAFT_X, BASIN_Y + k, up ? pumpHigh[k] : pumpLow[k]);
    for (k = 0; k < 2; k++)
    {
        streamCell(RAFT_X, pumpDockY[k], up ? pumpHigh[BASIN_H + k] : pumpLow[BASIN_H + k]);
        cellTo(RAFT_X, pumpDockY[k], up ? CELL_OPEN : CELL_SOLID);
    }
}

static void valveCell(u8 high)
{
    streamCell(VALVE_X, VALVE_Y, high ? pumpHigh[BASIN_H + 2] : pumpLow[BASIN_H + 2]);
}

/* the registers (also from lightVBlank, which clears the colour math) */
void waterRegs(void)
{
    R8(0x212D) = 0x02;   /* the sub screen: BG2, */
    R8(0x212F) = 0x02;   /* with its window: */
    R8(0x2123) = 0x30;   /* BG2 hidden outside window 1 */
    R8(0x2130) = 0x02;   /* colour math with the sub screen: */
    R8(0x2131) = 0x41;   /* half of each, on BG1 */
    R8(0x2132) = 0xE0;   /* (nothing on the sub screen: add black) */
}

static void ripFill(u16 *buf)
{
    u8 k, i = ripPh >> 2;
    u16 base = scrX - BASIN_X * 32;
    for (k = 0; k < 32; k++)
    {
        buf[k] = base + ripple[i & 31];
        i++;
    }
}

static void ripTable(u8 *tab, u16 buf)
{
    u8 k;
    for (k = 0; k < 7; k++)
    {
        *tab++ = 0xA0;   /* 32 lines, a value each */
        *tab++ = buf & 0xFF;
        *tab++ = buf >> 8;
    }
    *tab = 0;
}

/* n lines of v (a table's entry is at most 127, and 0 would end it) */
static void clipSeg(s16 n, u8 v)
{
    while (n > 127)
    {
        *clipP++ = 127;
        *clipP++ = v;
        n -= 127;
    }
    if (n <= 0) return;
    *clipP++ = n;
    *clipP++ = v;
}

static void clipFill(u8 *tab)
{
    s16 a = BASIN_Y * 32 - (s16)scrY, b = a + BASIN_H * 32;
    if (a < 0) a = 0;
    if (a > 224) a = 224;
    if (b < 0) b = 0;
    if (b > 224) b = 224;
    clipP = tab;
    clipSeg(a, 0);
    clipSeg(b - a, 2);
    clipSeg(224 - b, 0);
    *clipP++ = 1;        /* (and off for the next picture's first line) */
    *clipP++ = 0;
    *clipP = 0;
}

/* from rcqAnim, once the tile cache is set up for a map (the screen off) */
void pumpLoad(void)
{
    u8 i;
    if (waterOn)
    { /* the last room's: off */
        waterOn = 0;
        hdmaWater = 0;
        R8(0x420C) = hdmaLight | hdmaText;
        R8(0x212D) = 0;
        R8(0x212F) = 0;
        R8(0x2123) = 0;
        R8(0x2130) = 0;
        R8(0x2131) = 0;
        lightDirty = 1;
    }
    waterBusy = 0;
    if (curMap != MAP_PUMP) return;
    for (i = 0; i < WATER_TILES; i++)
    {
        waterSlot[i] = sFree[--stFreeTop];   /* (off the free stack for good, as the bosses' tiles are) */
        dmaCopyVram((u8 *)&water_chr + ((u16)i << 5), VRAM_BG1_CHR + (waterSlot[i] << 4), 32);
    }
    dmaCopyCGram(&water_pal, 7 * 16, 32);
    bgSetGfxPtr(1, VRAM_BG1_CHR);
    bgSetMapPtr(1, VRAM_BG2_MAP, SC_32x32);
    bgSetDisable(1);                         /* (not on the main screen) */
    waterN = (roomFlags[MAP_PUMP] & ROOM_WATER) ? WATER_ROWS : 0;
    for (i = 0; i < 32; i++)
    {
        if (i < WATER_ROWS) waterRow(i);
        else if (i == WATER_ROWS) { u8 c; for (c = 0; c < 32; c++) rowBuf[c] = 0; }
        dmaCopyVram((u8 *)rowBuf, VRAM_BG2_MAP + ((u16)i << 5), 64);
    }
    if (waterN)
    {
        basinCells(1);
        raftCells(1);
        valveCell(1);
    }
    rowPend = ripReady = 0;
    ripPh = ripSet = 0;
    shX = shY = 0;
    scrX = 0;
    scrY = 0;
    ripFill(ripA);
    ripFill(ripB);
    clipFill(clipA);
    clipFill(clipB);
    ripTable(ripTabA, (u16)ripA);
    ripTable(ripTabB, (u16)ripB);
    ripAddr = (u16)ripTabA;
    clipAddr = (u16)clipA;
    R8(0x4310) = 0x00;   /* channel 1: a byte at a time */
    R8(0x4311) = 0x2D;   /* to the sub screen's layers */
    R8(0x4312) = clipAddr & 0xFF;
    R8(0x4313) = clipAddr >> 8;
    R8(0x4314) = 0x7E;
    R8(0x4360) = 0x42;   /* channel 6: indirect, two bytes a line to one register: */
    R8(0x4361) = 0x0F;   /* BG2's horizontal scroll */
    R8(0x4362) = ripAddr & 0xFF;
    R8(0x4363) = ripAddr >> 8;
    R8(0x4364) = 0x7E;
    R8(0x4367) = 0x7E;
    waterOn = 1;
    hdmaWater = 0x42;
    waterRegs();
    R8(0x420C) = hdmaLight | hdmaText | hdmaWater;
}

/* A, facing (x, y): the valve */
u8 pumpInteract(s16 x, s16 y)
{
    if (!waterOn) return 0;
    if ((x >> 4) != VALVE_X) return 0;
    if ((y >> 4) != VALVE_Y) return 0;
    if (waterBusy) return 1;
    sfx(SFX_JING);
    waterT = 0;
    if (waterN)
    {
        waterBusy = 2;
        valveCell(0);
        raftCells(0);    /* the gates shut first */
    }
    else
    {
        waterBusy = 1;
        valveCell(1);
        basinCells(1);   /* nobody's in there: the valve is up on the floor */
    }
    return 1;
}

/* once a picture, after streamUpdate (its scroll is the one this picture will show) */
void pumpTick(void)
{
    if (!waterOn) return;
    if (waterBusy)
        if (!rowPend)
            if (++waterT >= FILL_STEP)
            {
                waterT = 0;
                if (waterBusy == 1)
                {
                    waterN++;
                    rowAt = WATER_ROWS - waterN;
                    rowPend = 2;       /* the new row, with its foam, then the one behind it without */
                }
                else
                {
                    waterN--;
                    rowAt = WATER_ROWS - 1 - waterN;
                    rowPend = 2;
                }
                waterRow(rowAt);
            }
    if (!ripReady)
    {
        ripPh++;
        ripFill(ripSet ? ripA : ripB);
        clipFill(ripSet ? clipA : clipB);
        ripReady = 1;
    }
}

/* the second row of a step; and the end of the fill */
static void pumpRowDone(void)
{
    if (rowPend == 2)
    {
        rowPend = 1;
        rowAt++;                       /* (filling: behind the foam. Draining: the new edge) */
        if (rowAt < WATER_ROWS)
        {
            waterRow(rowAt);
            return;
        }
    }
    rowPend = 0;
    if (waterBusy == 1)
    {
        if (waterN < WATER_ROWS) return;
        waterBusy = 0;
        raftCells(1);
        roomFlags[MAP_PUMP] |= ROOM_WATER;
        rowAt = 0;                     /* (the last row's foam goes) */
        rowPend = 1;
        waterRow(0);
    }
    else if (waterBusy == 2)
    {
        if (waterN) return;
        waterBusy = 0;
        basinCells(0);
        roomFlags[MAP_PUMP] &= ~ROOM_WATER;
    }
}

/* from rcqVBlank, right after the stream (so BG1's scroll went, or it didn't and this waits with it) */
void pumpVBlank(void)
{
    u16 l;
    if (!waterOn) return;
    if (miniOn) return;
    if (!(upN + wrN))
    {
        shX = scrX;
        shY = scrY;
        if (ripReady)
        {
            ripSet = !ripSet;          /* (the set just filled: B first) */
            ripAddr = ripSet ? (u16)ripTabB : (u16)ripTabA;
            R8(0x4362) = ripAddr & 0xFF;
            R8(0x4363) = ripAddr >> 8;
            clipAddr = ripSet ? (u16)clipB : (u16)clipA;
            R8(0x4312) = clipAddr & 0xFF;
            R8(0x4313) = clipAddr >> 8;
            ripReady = 0;
        }
    }
    l = shY - BASIN_Y * 32;
    R8(0x2110) = l & 0xFF;
    R8(0x2110) = l >> 8;
    /* window 1: the basin's columns on the screen (it's as wide as the screen, so some always shows) */
    if (shX <= BASIN_X * 32)
    {
        R8(0x2126) = BASIN_X * 32 - shX;
        R8(0x2127) = 255;
    }
    else
    {
        R8(0x2126) = 0;
        R8(0x2127) = BASIN_X * 32 + 255 - shX;
    }
    if (rowPend)
        if (vbFits(64))
        {
            dmaCopyVram((u8 *)rowBuf, VRAM_BG2_MAP + ((u16)rowAt << 5), 64);
            rowPend |= 0x80;           /* (the rest of the step in the main loop: pumpRows) */
        }
}

/* main loop, before pumpTick: a row went to VRAM, so on to the next */
void pumpRows(void)
{
    if (rowPend & 0x80)
    {
        rowPend &= 0x7F;
        pumpRowDone();
    }
}

/* for now, from the START menu */
extern u8 retMap, retX, retY;
void enterMap(u8 i);
void pumpEnter(void)
{
    closeText();
    retMap = curMap;
    retX = px >> 4;
    retY = py >> 4;
    px = PUMP_INX;
    py = PUMP_INY;
    heroDir = 1;
    enterMap(MAP_PUMP);
}
