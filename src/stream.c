/* River City Quest (SNES), stage 13: the map at double size, streamed.

   The game still thinks in 16 px cells (movement, collision, everything placed on the map), but the screen shows
   every cell 32 px wide: four by four 8x8 tiles, a metatile. A map is a grid of metatile numbers (sGrid, in RAM so
   it can change as chests open and bushes go), a table of metatiles (ROM, 16 tilemap words each) and its tiles
   (ROM: up to 2,048, more than BG1's 1,024 slots). So only what's on screen is in VRAM: the tilemap is a 64x64
   ring that holds the 33x29 tiles around the camera, and each slot of the tile cache counts the loaded tiles using
   it. Moving a tile's width loads a column (or row) and drops the one leaving; a tile nobody uses any more keeps
   its slot until it's needed (never-used slots go first, then the longest unused). A tile that isn't cached takes a
   slot and is copied in at the next VBlank (src/streamvb.asm). 33x29 tiles can use at most 957 different
   tiles, so the cache can't run out, short of a map pinning many animated tiles (then a blank tile is drawn).

   Map words: bits 0-10 the tile, 11-13 the palette, 14-15 the flips. */
#include <snes.h>
#include "game.h"

#define SLOTS 1024
#define LW 35   /* the loaded area: the 33x29 tiles a screen can touch and one more all round, */
#define LH 31   /* so a new edge is loaded a few frames at a time before it comes into view */
#define CHUNK 16 /* tiles of an edge loaded a frame (walking: an edge every 2.7 frames; the bike: every 2) */
#define WRQ 96
#define UPQ 96
/* stage 16: with the screen on, a frame's queue is kept small enough to go in one VBlank on a real SNES (a tile
   copy with its setup is 0.65 of a scanline; tilemap words go by DMA, 0.6 a run and 1 for each 60 words; 2.5 to
   start (measured, -DSTREAMPROF). It starts at line 232; the budget counts 0.75 a tile and 1 a run).
   streamVBlankBudget sends the whole queue or none of it, so a word never goes before its tile. */
#define FRAME_UP 16
#define FRAME_WR 90
#define FRAME_RN 5   /* no more words once there are this many runs (an edge is three at most) */

extern u16 sGrid[], sSlotOf[], sRef[], sFree[], gridRow[];
extern u16 upAddr[], upDst[], tsAddr[];
extern u8 tsBank[];
extern u16 upBank[], upHead;
extern u16 rnN, rnHead;   /* the runs the queued words make */
extern u16 upN, wrN, scrX, scrY, stFreeTop, stTW, stTH;
void streamSetTs(u8 k, u8 *chunk);
void streamSetMeta(u8 *meta);
void streamVBlank(void);
/* (src/streamvb.asm) n tiles from (tx, ty) stepping (dx, dy): put 1 loads them, 0 drops them */
void stLine(u16 tx, u16 ty, u16 dx, u16 dy, u16 n, u8 put);
void streamReset(u8 *grid, u16 cells, u16 s0);
u8 *sGridSrc;
u16 sCells;

u8 sCW;         /* the map's width in cells */
u16 sL, sT;     /* the loaded area's top-left tile */
u8 sLive;       /* the ring holds the loaded area (off between maps and in the minigames) */
u8 sBlank;      /* forced blank */
/* changed cells waiting for room in the queues, and how many rows of the first are done */
static void cellsPending(void);
#define PENDQ 32
static u8 pcX[PENDQ], pcY[PENDQ], pcN, pcR;
static void opFinish(void);


static void queueUp(u16 id, u16 slot)
{
    u16 n = upN;
    if (n >= UPQ)
    {
        streamVBlank();
        n = 0;
    }
    upAddr[n] = tsAddr[id >> 10] + ((id & 1023) << 5);
    upBank[n] = tsBank[id >> 10];
    upDst[n] = VRAM_BG1_CHR + (slot << 4);
    upN = n + 1;
}

/* from rcqVBlank: the whole queue if it fits what's left of VBlank, else none of it this time, nor the scroll. Split, a tilemap word could go before the tile it shows. (src/streamvb.asm still checks the beam before
   each copy, as a last guard.) */
#ifdef STREAMPROF
u16 spU[32], spW[32], spL[32], spR[32], spS[32];
#endif
extern u8 mirrorINIDISP;
static u8 skipN;
void streamVBlankBudget(void)
{
    u16 l, need, u;
    if (!(mirrorINIDISP & 0x80))
    {
        l = vlineNow();
        u = upN - (upHead >> 1);
        need = (u >> 1) + (u >> 2) + 1 + (rnN - (rnHead >> 1)) + (wrN >> 6) + 3;   /* (more than the measured cost) */
        if ((l < 225 || l + need > 257) && skipN < 3)
        {
            skipN++;
            return;   /* (the scroll waits too: moved on its own it would show the edge not loaded yet) */
        }
        /* (after three frames waiting it goes anyway: the assembly checks the beam before each copy, sends the words
           only after all the tiles and the scroll only after all the words) */
    }
    skipN = 0;
#ifdef STREAMPROF
    { extern u16 spU[32], spW[32], spL[32]; static u8 spK; u16 a = vlineNow(), uu = upN, ww = wrN; spS[spK] = a; spR[spK] = rnN; streamVBlank(); spU[spK] = uu; spW[spK] = ww; spL[spK] = vlineNow() - a; spK = (spK + 1) & 31; return; }
#endif
    streamVBlank();
}

/* ---- from the map loader ---- */

/* a new map: its tile set (two 32 KB chunks), metatiles and grid; w, h in 16 px cells */
void streamInit(u8 *ts0, u8 *ts1, u8 *meta, u8 *grid, u8 w, u8 h)
{
    u16 i, r;
    sLive = 0;
    streamSetTs(0, ts0);
    streamSetTs(1, ts1);
    streamSetMeta(meta);
    sCW = w;
    stTW = (u16)w << 2;
    stTH = (u16)h << 2;
    sGridSrc = grid;
    sCells = (u16)w * h;
    for (i = 0, r = 0; i < 64; i++, r += (u16)w * 2) gridRow[i] = r;
    upN = upHead = wrN = rnN = rnHead = 0;
    pcN = pcR = 0;
}

/* the animated tiles (ids first.. first+count-1) live in the top slots for good; the rest are the cache.
   Returns the first pinned slot. */
u16 streamPin(u16 first, u16 count)
{
    u16 i, s0 = SLOTS - count;
    sBlank = 1;
    streamReset(sGridSrc, sCells, s0);   /* (the grid, an empty cache and the free stack) */
    queueUp(0, 0);   /* slot 0: the blank tile (tile 0 of every map), for outside the map */
    for (i = 0; i < count; i++)
    {
        sSlotOf[first + i] = s0 + i;
        sRef[s0 + i] = 0x4000;
        queueUp(first + i, s0 + i);
    }
    return s0;
}

/* forced blank: the whole loaded area, from the camera */
static u16 tgtL, tgtT;   /* where the loaded area should be: one tile up and left of the camera's */
u8 opK;                  /* the edge being loaded: 0 none, 1 east (sL goes up), 2 west, 3 south, 4 north */
u16 opI;                 /* how much of it is done */

static void target(void)
{
    u16 l = camX >> 2, t = camY >> 2;
    tgtL = l ? l - 1 : 0;
    tgtT = t ? t - 1 : 0;
}

void streamFull(void)
{
    u16 y;
    sBlank = 1;
    /* (anything still loaded from before is forgotten: refcounts start from the pins) */
    target();
    sL = tgtL;
    sT = tgtT;
    opK = 0;
    for (y = 0; y < LH; y++)
    {
        stLine(sL, sT + y, 1, 0, LW, 1);
        streamVBlank();   /* (a row at a time: the queues hold 96) */
    }
    scrX = camX << 1;
    scrY = camY << 1;
    sLive = 1;   /* (sBlank stays on until the first scrolled frame: the room's chests and doors are set up meanwhile) */
}

/* up to n tiles more of the edge being loaded (each: the opposite edge's tile dropped, the new one put);
   returns how many */
static u16 opStep(u16 n)
{
    u16 len = opK <= 2 ? LH : LW, m = len - opI, room, cu = sBlank ? UPQ : FRAME_UP, cw = sBlank ? WRQ : FRAME_WR;
    room = wrN < cw ? cw - wrN : 0;
    if (!sBlank && rnN >= FRAME_RN) room = 0;
    if (upN >= cu) room = 0;
    else if (cu - upN < room) room = cu - upN;
    if (n > m) n = m;
    if (n > room) n = room;
    if (!n) return 0;
    switch (opK)
    {
    case 1:
        stLine(sL, sT + opI, 0, 1, n, 0);
        stLine(sL + LW, sT + opI, 0, 1, n, 1);
        break;
    case 2:
        stLine(sL + LW - 1, sT + opI, 0, 1, n, 0);
        stLine(sL - 1, sT + opI, 0, 1, n, 1);
        break;
    case 3:
        stLine(sL + opI, sT, 1, 0, n, 0);
        stLine(sL + opI, sT + LH, 1, 0, n, 1);
        break;
    default:
        stLine(sL + opI, sT + LH - 1, 1, 0, n, 0);
        stLine(sL + opI, sT - 1, 1, 0, n, 1);
        break;
    }
    opI += n;
    if (opI >= len)
    {
        if (opK == 1) sL++;
        else if (opK == 2) sL--;
        else if (opK == 3) sT++;
        else sT--;
        opK = 0;
    }
    return n;
}

/* is the screen still inside the loaded area (with the edge under way not counted)? */
static u8 urgent(void)
{
    return sL + 1 < tgtL || tgtL + 1 < sL || sT + 1 < tgtT || tgtT + 1 < sT;
}

/* keep the camera inside what's loaded (an edge under way counts as not loaded, on both sides). The sprites are
   drawn from the same camera, so when the stream falls behind the view waits for it, hero and all. */
static void camInside(void)
{
    u16 lo = sL, hi = sL + LW - 33, c;
    if (opK == 1) lo++;
    if (opK == 2) hi--;
    c = camX >> 2;
    if (c < lo) camX = lo << 2;
    else if (c > hi) camX = (hi << 2) + 3;
    lo = sT;
    hi = sT + LH - 29;
    if (opK == 3) lo++;
    if (opK == 4) hi--;
    c = camY >> 2;
    if (c < lo) camY = lo << 2;
    else if (c > hi) camY = (hi << 2) + 3;
}

/* once a picture (not once a game step: the queue goes once a picture), after camX and camY are where the game
   wants them: CHUNK tiles of edge, more if the camera would leave what's loaded; then the camera is kept inside */
void streamUpdate(void)
{
    u16 budget = CHUNK, used;
    u8 hurry;
    if (!sLive) return;
    sBlank = 0;
    if (upN + wrN)
    { /* the last lot hasn't gone yet: stay where it will put us, and add nothing */
        camX = scrX >> 1;
        camY = scrY >> 1;
        return;
    }
    cellsPending();   /* changed cells go first */
    target();
    for (;;)
    {
        if (!opK)
        {
            if (sL < tgtL) opK = 1;
            else if (sL > tgtL) opK = 2;
            else if (sT < tgtT) opK = 3;
            else if (sT > tgtT) opK = 4;
            else break;
            opI = 0;
        }
        hurry = urgent();
        used = opStep(hurry ? 255 : budget);
        if (!used) break;   /* (the queues are full) */
        if (!hurry)
        {
            if (used >= budget) break;
            budget -= used;
        }
    }
    camInside();
    scrX = camX << 1;
    scrY = camY << 1;
}

/* finish the edge under way (before a cell changes: the loaded area must be one rectangle) */
static void opFinish(void)
{
    while (opK)
        if (!opStep(255))
        {
            if (!sBlank) return;   /* (can't happen: the queues hold more than an edge and a cell) */
            streamVBlank();
        }
}

/* a cell changed (a chest opens, a bush is cut, a door unlocks): a row of its tiles, where it's loaded */
static void cellRow(u16 x0, u16 y, u8 put)
{
    u16 a = x0, b = x0 + 4;
    if (y < sT || y >= sT + LH) return;
    if (a < sL) a = sL;
    if (b > sL + LW) b = sL + LW;
    if (a >= b) return;
    stLine(a, y, 1, 0, b - a, put);
}

/* changed cells waiting to be drawn, a row of four tiles at a time (a whole cell's 16 tiles are more than one
   VBlank takes). The loaded area must be one rectangle, so an edge under way is finished first. */
static void cellsPending(void)
{
    u8 i;
    u16 x0, y;
    while (pcN)
    {
        if (opK) opFinish();
        if (opK) return;
        if (mirrorINIDISP & 0x80) streamVBlank();
        else if (upN + 4 > FRAME_UP) return;
        else if (wrN + 4 > FRAME_WR) return;
        else if (rnN >= FRAME_RN) return;
        x0 = (u16)pcX[0] << 2;
        y = ((u16)pcY[0] << 2) + pcR;
        cellRow(x0, y, 0);
        cellRow(x0, y, 1);
        pcR++;
        if (pcR < 4) continue;
        pcR = 0;
        pcN--;
        for (i = 0; i < pcN; i++)
        {
            pcX[i] = pcX[i + 1];
            pcY[i] = pcY[i + 1];
        }
    }
    if (mirrorINIDISP & 0x80) streamVBlank();
}

/* The grid changes at once (an edge loaded from now on shows the new cell); what's on screen when there's room. */
void streamCell(u8 cx, u8 cy, u16 meta)
{
    sGrid[cy * sCW + cx] = meta;
    if (!sLive) return;
    if (pcN < PENDQ)
    {
        pcX[pcN] = cx;
        pcY[pcN] = cy;
        pcN++;
    }
    if (mirrorINIDISP & 0x80) cellsPending();
}

/* the minigames, album and title use BG1 their own way */
void streamStop(void)
{
    sLive = 0;
    upN = upHead = wrN = rnN = rnHead = 0;
}
