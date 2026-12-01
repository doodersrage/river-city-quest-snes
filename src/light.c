/* Day and night, and dark rooms (stage 8; web systems.js dark(), drawNight, draw.js drawLight).

   A day is 36000 frames (ten minutes), starting at 9 in the morning. Outdoors it gets dark
   from 5 to 8 in the evening and light again from 5 to 7 in the morning; rooms the web game
   doesn't light (dungeons, caves, museums) are always dark. Darkness is colour math: the
   screen's BG1, sprites in palettes 4-7 and the backdrop get a fixed colour subtracted (and
   halved at full dark), except inside two windows, each a circle of light from an HDMA table
   built by lightCircle (lightcircle.asm): one around the hero, bigger with the Gas Lantern, and one
   on the nearest lit brazier, wall torch, street lamp or lit window. Text (BG3) and the
   hero and townsfolk (sprite palettes 0-3) stay bright, as do the HUD rows. */
#include "game.h"

extern u8 lightTab1[], lightTab2[], lightTab3[], lightTab4[];
extern u16 lightPrev[8];
static u8 lightBack, lightBR1[2], lightBR2[2];
static s16 lightBX1[2], lightBY1[2], lightBX2[2], lightBY2[2];
void lightCircle(const u8 *hw, u16 which, s16 cx, s16 cy, u16 r);
extern u8 *brazPtr;
extern u8 roomBraz[];
extern u8 hasLantern;

#define DAY 36000
#define HOUR 1500

#define REG_WOBJSEL (*(vuint8 *)0x2125)
#define REG_WOBJLOG (*(vuint8 *)0x212B)
#define REG_TMW (*(vuint8 *)0x212E)
#define REG_TSW (*(vuint8 *)0x212F)
#define REG_CGWSEL (*(vuint8 *)0x2130)
#define REG_CGADSUB (*(vuint8 *)0x2131)
#define REG_COLDATA (*(vuint8 *)0x2132)
#define REG_DMAP(c) (*(vuint8 *)(0x4300 + (c) * 16))
#define REG_BBAD(c) (*(vuint8 *)(0x4301 + (c) * 16))
#define REG_A1TL(c) (*(vuint8 *)(0x4302 + (c) * 16))
#define REG_A1TH(c) (*(vuint8 *)(0x4303 + (c) * 16))
#define REG_A1B(c) (*(vuint8 *)(0x4304 + (c) * 16))

u16 dayClock;
u8 darkLevel;           /* 0 light .. 4 full dark */
u8 lightR1, lightR2;    /* radii drawn (0 none) */
s16 lightX1, lightY1, lightX2, lightY2;
u8 lightDirty;
u8 hdmaLight, hdmaText; /* HDMA channels on: the light's (4, 5) and the text window's gradient (2, 3) */
u8 srcMap, srcR;     /* the light chosen for window 2, in map pixels */
s16 srcX, srcY, scanX, scanY;
u16 scanI, scanBest;
u8 scanR;

static const u8 *hwFor(u8 r)
{
    switch (r)
    {
    case 30: return hw30;
    case 64: return hw64;
    case 76: return hw76;
    case 88: return hw88;
    case 92: return hw92;
    case 96: return hw96;
    case 108: return hw108;
    default: return hw120;
    }
}

void lightInit(void)
{
    u16 a;
    u8 k;
    dayClock = 4500; /* 9 in the morning */
    hdmaLight = 0; /* (WRAM isn't cleared at power-on: an HDMAEN built from garbage turns on channels nobody set up) */
    hdmaText = 0;
    REG_HDMAEN = 0;
    darkLevel = 0;
    lightR1 = lightR2 = 255;
    lightDirty = 1;
    /* HDMA 4 -> WH0/WH1 (window 1), HDMA 5 -> WH2/WH3 (window 2), two registers a line
       (PVSnesLib's vblank sends the sprites over DMA channel 7, so not that one) */
    a = (u16)lightTab1;
    REG_DMAP(4) = 0x01;
    REG_BBAD(4) = 0x26;
    REG_A1TL(4) = a & 255;
    REG_A1TH(4) = a >> 8;
    REG_A1B(4) = 0x7E;
    a = (u16)lightTab2;
    REG_DMAP(5) = 0x01;
    REG_BBAD(5) = 0x28;
    REG_A1TL(5) = a & 255;
    REG_A1TH(5) = a >> 8;
    REG_A1B(5) = 0x7E;
    for (k = 0; k < 8; k++) lightPrev[k] = 112; /* first call clears every line */
    for (k = 0; k < 24; k++)
    { /* the HUD rows of window 1 are always lit: left 0, right 255 */
        lightTab1[1 + k * 2] = 0;
        lightTab1[2 + k * 2] = 255;
        lightTab3[1 + k * 2] = 0;
        lightTab3[2 + k * 2] = 255;
    }
    lightCircle(hw30, 0, 0, 0, 0);
    lightCircle(hw30, 1, 0, 0, 0);
    lightCircle(hw30, 2, 0, 0, 0);
    lightCircle(hw30, 3, 0, 0, 0);
    lightBack = 1; /* (set A shown, B drawn next) */
    lightBR1[0] = lightBR1[1] = lightBR2[0] = lightBR2[1] = 0;
    srcMap = 255;
}

/* web dark(): 1 from 8pm to 5am, ramping over 5-8pm and 5-7am; here in steps 0..4 */
u8 nightLevel(void)
{
    u16 c = dayClock;
    if (c >= 14 * HOUR && c < 23 * HOUR) return 4;          /* 8pm - 5am */
    if (c >= 11 * HOUR && c < 14 * HOUR) return (c - 11 * HOUR) / (HOUR * 3 / 4); /* 5pm - 8pm */
    if (c >= 23 * HOUR) return 4 - (c - 23 * HOUR) / (HOUR / 2); /* 5am - 6am */
    if (c < HOUR) return 2 - c / (HOUR / 2);                  /* 6am - 7am */
    return 0;
}

u8 isNight(void)
{
    return nightLevel() >= 3;
}

/* once a game frame: the clock, how dark it is, and where the light falls */
void lightFrame(void)
{
    u8 kind = mapDark[curMap], r1, r2, k;
    u16 d;
    s16 hx, hy, x, y, bx, by;
    u8 *b;
    if (boxState != BOX_MENU && ++dayClock >= DAY)
    {
        dayClock = 0;
        newDay(); /* stage 15d: the calendar */
    }
    darkLevel = kind == 1 ? 0 : kind >= 2 ? 4 : nightLevel();
    r1 = r2 = 0;
    hx = SX(px);
    hy = SY(py) - 4;   /* (the middle of the 32 px hero) */
    bx = by = 0;
    if (darkLevel)
    {
        r1 = kind >= 2 ? (hasLantern ? 120 : 76) : (hasLantern ? 108 : 64);   /* (stage 13d: twice the web's, for 32 px cells) */
        /* the nearest light: lit braziers, then the map's torches, lamps and lit windows. The search
           runs a few lights a frame (it's slow C on this CPU) and commits after each full pass. */
        if (srcMap != curMap)
        {
            srcMap = curMap;
            srcR = 0;
            scanI = 0xFFFF;
        }
        if (scanI == 0xFFFF)
        {
            scanI = lightOff[curMap];
            scanBest = 0xFFFF;
            scanR = 0;
            if (kind >= 2 && brazPtr)
                for (k = 0; k < brazPtr[0]; k++)
                    if (roomBraz[curMap] & (1 << k))
                    {
                        b = brazPtr + 1 + k * 10;
                        x = b[0] * 16 + 8;
                        y = b[1] * 16 + 6;
                        d = ABS(x - px) + ABS(y - py);
                        if (d < scanBest)
                        {
                            scanBest = d;
                            scanX = x;
                            scanY = y;
                            scanR = 88;
                        }
                    }
        }
        for (k = 0; k < 2; k++)
        {
            if (scanI >= lightOff[curMap + 1])
            {
                srcX = scanX;
                srcY = scanY;
                srcR = scanR;
                scanI = 0xFFFF;
                break;
            }
            b = (u8 *)lightData + scanI * 3;
            scanI++;
            if (b[2] == 3 && !(pins & (1 << CHAL_LAMPS))) continue; /* stage 15b: Church Hill's lamps, once the Lamplighter's pin is won */
            x = b[0] << 1;
            y = b[1] << 1;
            d = ABS(x - px) + ABS(y - py);
            if (d < scanBest && d < 300)
            {
                scanBest = d;
                scanX = x;
                scanY = y;
                scanR = b[2] == 0 ? 92 : b[2] == 2 ? 30 : 96;
            }
        }
        if (srcR)
        {
            r2 = srcR;
            bx = SX(srcX);
            by = SY(srcY);
        }
    }
    /* stage 16: two sets of tables. HDMA reads the shown one all frame while the CPU draws the other (drawn
       straight into the one being read, a moving circle tore into lines on a real SNES), then the HDMA
       addresses swap; they take effect at the next frame's start. Each set remembers what's on it. */
    {
        u8 lf = lightBack ^ 1, lb = lightBack, m1, m2;  /* (not f, b: b is a pointer out there) */
        u16 a;
        /* (plain ifs: 816-tcc's value of an && expression came out wrong here) */
        m1 = 1;
        if (lightBR1[lf] != r1) m1 = 0;
        else if (r1)
        {
            if (lightBX1[lf] != hx) m1 = 0;
            if (lightBY1[lf] != hy) m1 = 0;
        }
        /* (the second light follows the camera every other frame: a full redraw costs a lot of a frame) */
        m2 = 1;
        if (lightBR2[lf] != r2) m2 = 0;
        else if (r2 && (frameCount & 1))
        {
            if (lightBX2[lf] != bx) m2 = 0;
            if (lightBY2[lf] != by) m2 = 0;
        }
        if (m1 + m2 < 2)   /* ("!m1 || !m2" compiled to never true: 816-tcc and two negations) */
        {
            if (lightBR1[lb] != r1 || (r1 && (lightBX1[lb] != hx || lightBY1[lb] != hy)))
            {
                lightBR1[lb] = r1;
                lightBX1[lb] = hx;
                lightBY1[lb] = hy;
                lightCircle(hwFor(r1), lb << 1, hx, hy, r1);
            }
            if (lightBR2[lb] != r2 || (r2 && (lightBX2[lb] != bx || lightBY2[lb] != by)))
            {
                lightBR2[lb] = r2;
                lightBX2[lb] = bx;
                lightBY2[lb] = by;
                lightCircle(hwFor(r2), (lb << 1) + 1, bx, by, r2);
            }
            a = lb ? (u16)lightTab3 : (u16)lightTab1;
            REG_A1TL(4) = a & 255;
            REG_A1TH(4) = a >> 8;
            a = lb ? (u16)lightTab4 : (u16)lightTab2;
            REG_A1TL(5) = a & 255;
            REG_A1TH(5) = a >> 8;
            lightBack = lf;
        }
    }
    lightR1 = r1; /* (the radii in force, for the play test) */
    lightR2 = r2;
    lightDirty = 1;
}

/* in vertical blank: the colour math registers for this frame */
void lightVBlank(void)
{
    u8 kind;
    if (!lightDirty || miniOn) return; /* a minigame keeps the screen as it is */
    lightDirty = 0;
    if (hurtT)
    { /* stage 15b: hurt, the screen washes red and fades (web hurtT: #e83048 at up to .35) */
        REG_CGWSEL = 0x00;
        REG_CGADSUB = 0x01 | 0x02 | 0x10 | 0x20;
        REG_COLDATA = 0x20 | (hurtT * 10 / 12);
        REG_COLDATA = 0x40 | (hurtT * 2 / 12);
        REG_COLDATA = 0x80 | (hurtT * 3 / 12);
        return;
    }
    if (!darkLevel)
    {
        hdmaLight = 0;
        REG_HDMAEN = hdmaText | hdmaWater;
        kind = weatherTint();
        if (kind == 1)
        { /* rain: a darker, bluer sky (web rgba(28,36,64,.2)) */
            kind = boltLevel(); /* stage 24: lightning lifts the rain's dark, then adds a little light */
            REG_CGWSEL = 0x00;
            if (kind < 4)
            {
                REG_CGADSUB = 0x80 | 0x01 | 0x10 | 0x20;
                REG_COLDATA = 0x20 | (4 - kind);
                REG_COLDATA = 0x40 | (kind < 3 ? 3 - kind : 0);
                REG_COLDATA = 0x80 | (kind ? 0 : 1);
            }
            else
            {
                REG_CGADSUB = 0x01 | 0x10 | 0x20;
                REG_COLDATA = 0x20 | (kind - 4);
                REG_COLDATA = 0x40 | (kind - 4);
                REG_COLDATA = 0x80 | (kind - 3);
            }
        }
        else if (kind == 2)
        { /* fog and snow: washed out (web rgba(200,208,220,.2)) */
            REG_CGWSEL = 0x00;
            REG_CGADSUB = 0x01 | 0x20;
            REG_COLDATA = 0x20 | 4;
            REG_COLDATA = 0x40 | 4;
            REG_COLDATA = 0x80 | 5;
        }
        else
            REG_CGADSUB = 0;
        if (waterOn) waterRegs(); /* stage 23 */
        return;
    }
    kind = mapDark[curMap];
    REG_WOBJSEL = 0xA0; /* colour window = window 1 and window 2 */
    REG_WOBJLOG = 0;    /* OR */
    REG_TMW = 0;
    REG_TSW = 0;
    REG_CGWSEL = 0x20;  /* no colour math inside the colour window; math against the fixed colour */
    if (darkLevel >= 4)
    {
        /* subtract, halve: BG1, sprites (palettes 4-7) and the backdrop */
        REG_CGADSUB = 0x80 | 0x40 | 0x01 | 0x10 | 0x20;
        if (kind == 3)
        { /* the tunnel: web rgba(20,4,24,.72), a purple dark */
            REG_COLDATA = 0x20 | 2;
            REG_COLDATA = 0x40 | 5;
            REG_COLDATA = 0x80 | 1;
        }
        else
        { /* web rgba(8,6,24,.68) / the night's navy */
            REG_COLDATA = 0x20 | 4;
            REG_COLDATA = 0x40 | 3;
            REG_COLDATA = 0x80 | 0;
        }
    }
    else
    {
        /* dusk and dawn: subtract a little, bluer as it gets darker */
        REG_CGADSUB = 0x80 | 0x01 | 0x10 | 0x20;
        REG_COLDATA = 0x20 | (darkLevel * 3);
        REG_COLDATA = 0x40 | (darkLevel * 3);
        REG_COLDATA = 0x80 | darkLevel;
    }
    hdmaLight = 0x30;
    REG_HDMAEN = 0x30 | hdmaText | hdmaWater;
}
