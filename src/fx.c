/* River City Quest (SNES), stage 15b: particles and the hurt flash (web burst(), kill() and hurtT).
   Up to eight dots fly out and fall a little, in the hook's sprite slots 70-77 (only while the hook is put away).
   Being hurt tints the screen red for a moment with colour math, as the web game washes it red. */
#include <snes.h>
#include "game.h"

#define MAX_PART 8
#define OAM_PART 70
#define GLINT 127 /* a partVY that means it keeps still */
u8 partLife[MAX_PART], partTile[MAX_PART], partPal[MAX_PART], partAny;
s16 partX[MAX_PART], partY[MAX_PART], partVX[MAX_PART], partVY[MAX_PART]; /* sixteenths of a world pixel */
u8 hurtT;

/* eight directions, a unit circle in sixteenths */
static const s8 cosT[8] = {16, 11, 0, -11, -16, -11, 0, 11};
static const s8 sinT[8] = {0, 11, 16, 11, 0, -11, -16, -11};

/* n dots from (x, y) (world pixels). kind: FX_HURT red and white, FX_LEAF green, FX_PUFF grey and white, FX_CLANK white */
void burst(s16 x, s16 y, u8 n, u8 kind)
{
    u8 k, d, sp;
    if (hookSt) return;
    for (k = 0; k < MAX_PART && n; k++)
    {
        if (partLife[k]) continue;
        d = rnd() & 7;
        sp = 10 + (rnd() & 15);
        partX[k] = x << 4;
        partY[k] = y << 4;
        partVX[k] = cosT[d] * sp / 16;
        partVY[k] = sinT[d] * sp / 16 - 4;
        partLife[k] = 14 + (rnd() & 7);
        partPal[k] = PAL_HUD;
        if (kind == FX_HURT) partTile[k] = (n & 1) ? OBJ_PART : OBJ_PART + 1;
        else if (kind == FX_LEAF) partTile[k] = OBJ_PART + 3, partPal[k] = 6;
        else if (kind == FX_PUFF) partTile[k] = (n & 1) ? OBJ_PART + 2 : OBJ_PART + 1;
        else partTile[k] = OBJ_PART + 1;
        n--;
        partAny = 1;
    }
}

/* stage 24: now and then, in clear weather, a glint on the river or a pond somewhere on the screen. It keeps still.
   It's kept cheap: only where there's water (fxWater, when the map loads), no division, and not when the last picture
   was late. */
extern u8 wx;
u8 fxHasWater, fxLate;

/* the map's grid has just been copied: is there any water outdoors? */
void fxWater(void)
{
    u16 n;
    u8 c;
    fxHasWater = 0;
    if (mapW != 32) return;
    for (n = 0; n < COL_STRIDE * 22; n++)
    {
        c = colGrid[n];
        if (c == CELL_RIVER) fxHasWater = 1;
        if (c == CELL_WATER) fxHasWater = 1;
        if (fxHasWater) return;
    }
}

static void glintTick(void)
{
    s16 x, y;
    u8 k, c;
    if (!fxHasWater) return;
    if (frameCount & 15) return;
    if (fxLate) return;
    if (wx) return;
    if (hookSt) return;
    x = camX + (rnd() & 127);
    y = camY + 12 + (rnd() & 63) + (frameCount & 16);
    if (x < 0 || y < 0 || x >= MAP_PX_W || y >= MAP_PX_H) return;
    c = colGrid[(y >> 4) * COL_STRIDE + (x >> 4)];
    if (c != CELL_RIVER && c != CELL_WATER) return;
    for (k = 0; k < MAX_PART; k++)
    {
        if (partLife[k]) continue;
        partX[k] = x << 4;
        partY[k] = y << 4;
        partVX[k] = 0;
        partVY[k] = GLINT;
        partLife[k] = 14;
        partPal[k] = PAL_HUD;
        partTile[k] = OBJ_PART + 1;
        partAny = 1;
        return;
    }
}

/* main loop: move and draw them; count down the red */
void fxTick(void)
{
    u8 k, any = 0;
    s16 sx, sy;
    if (hurtT)
    {
        hurtT--;
        lightDirty = 1;
    }
    glintTick();
    if (!partAny) return;
    for (k = 0; k < MAX_PART; k++)
    {
        if (!partLife[k] || hookSt)
        {
            if (partLife[k]) partLife[k] = 0;
            sprHide(OAM_PART + k);
            continue;
        }
        partLife[k]--;
        if (partVY[k] != GLINT)
        {
            partX[k] += partVX[k];
            partY[k] += partVY[k];
            partVY[k] += 1; /* a little gravity */
        }
        sx = SX(partX[k] >> 4) - 4;
        sy = SY(partY[k] >> 4) - 4;
        if (!partLife[k] || sx < -8 || sx > 256 || sy < -8 || sy > 224)
        {
            partLife[k] = 0;
            sprHide(OAM_PART + k);
            continue;
        }
        any = 1;
        sprPut(OAM_PART + k, 0, sx, sy, 3, 0, partTile[k], partPal[k]);
    }
    partAny = any;
}

/* a new map: none carry over */
void fxReset(void)
{
    u8 k;
    for (k = 0; k < MAX_PART; k++)
    {
        if (partLife[k]) sprHide(OAM_PART + k);
        partLife[k] = 0;
    }
    partAny = 0;
    hurtT = 0;
}
