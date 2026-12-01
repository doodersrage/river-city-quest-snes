/*---------------------------------------------------------------------------------
    River City Quest for the Super Nintendo
    Stage 1: walk the 24 outdoor neighborhoods of Richmond.
    Stage 2: read signs and landmarks, talk to the people standing around town.
    Stage 3: fighting lives in combat.c.
---------------------------------------------------------------------------------*/
#include "game.h"

/* VRAM layout (word addresses, see game.h): BG1 tiles 0x0000, BG1 map 0x4000 (64x64),
   BG3 font 0x5000, BG3 map 0x5800, sprites 0x6000 (hero 0-31), boss art 0x7000 (tiles 256+). */
#define VRAM_OBJ_NPC (VRAM_OBJ_CHR + 32 * 16) /* NPCs from tile 32 */
#define NPC_BYTES (9 * 256)  /* one person's frames */
u8 *npcChr;              /* the map's people: 9 frames each, 256 bytes a frame */
u8 npcShown[MAX_NPCS];
u8 npcPend;               /* a frame waiting for the next VBlank: from npcSrc to npcDst */
u8 *npcSrc;
u16 npcDst;


#define PRIO 0x2000 /* tilemap priority bit: the box draws over sprites */
#define BOX_ROWS 8

extern void rcqLoadMap(u8 i);
void drawHero(void);

u8 *colGrid;  /* 32x22 cells (stride 32): CELL_SOLID, CELL_DOOR, CELL_EXIT */
u8 mapW, mapH;
u8 *doors;    /* count, then tx, ty, target map, need */
u8 *chests;   /* count, then tx, ty, id, effect, amount, text, 4 tilemap words */
u8 retMap, retX, retY; /* where an interior's exit leads */
u8 chestOpen[SV_CHESTB + SVX_CHESTB];

u8 *bushes;   /* count, then tx, ty, 4 tilemap words of cut ground */
u8 colRam[COL_STRIDE * 22]; /* the collision grid, copied to RAM so cut bushes open up */

/* 2x2-cell tile changes to copy into the BG1 tilemap during the next vblank */
#define MAX_PATCH 16
u16 patchWords[MAX_PATCH][4];
u16 patchAddr[MAX_PATCH];
u8 patchCount;
u8 *wld;      /* reads, NPCs and texts for the current map */
u8 curMap;
s16 px, py;   /* player centre in map pixels */
s16 camX, camY;
u8 heroDir;   /* 0 down, 1 up, 2 left, 3 right */
u8 step;
u16 frameCount;

u8 npcCount;
s16 npcX[MAX_NPCS], npcY[MAX_NPCS];
u8 npcDir[MAX_NPCS], npcTalk[MAX_NPCS];

/* ---------- sprites: only touch OAM entries that change ---------- */
u8 oamShown[128]; /* 0 hidden, 1 shown small, 2 shown large */

/* (sprHide is a macro in game.h: a slot that's already hidden costs no call) */
u8 sprHideF(u8 slot)
{
    oamSetEx(slot * 4, OBJ_SMALL, OBJ_HIDE);
    oamShown[slot] = 0;
    return 0;
}

/* sprPut: src/sprput.asm (stage 16: as C it cost more than a scanline a sprite) */

/* ---------- the text box ---------- */
#define BOX_CLOSED 0
#define BOX_TYPING 1
#define BOX_PAGE 2 /* page full, waiting for A */
#define BOX_END 3  /* text done, waiting for A */
#define BOX_ASK 6  /* a question: pick one of askN answers */
#define BOX_SHOP 4 /* shop list */

u8 shopId, shopCur, shopTop, shopCount, shopReturn;
u8 *shopBase;
u8 shopOwned[2][MAX_SHOP_ITEMS];

u16 boxMap[BOX_ROWS * 32];
u8 boxState, boxTop, boxDirty;
u8 boxLine, boxCol;
u8 *txt;

/* Stage 12: the window's gradient. While a window is open, HDMA channels 2 and 3 rewrite the two text fills
   (CGRAM 1 and 5) every other line: Chrono Trigger blue at the top fading to deep navy at the bottom. */
#define REG_DMAP(c) (*(vuint8 *)(0x4300 + (c) * 16))
#define REG_BBAD(c) (*(vuint8 *)(0x4301 + (c) * 16))
#define REG_A1TL(c) (*(vuint8 *)(0x4302 + (c) * 16))
#define REG_A1TH(c) (*(vuint8 *)(0x4303 + (c) * 16))
#define REG_A1B(c) (*(vuint8 *)(0x4304 + (c) * 16))
extern u8 hdmaLight, hdmaText;
u8 gradA[200], gradB[200];
u8 gradTop = 255;
u16 gradAddrA, gradAddrB;

static u16 gi;
static void gradPut(u8 n, u16 col)
{
    gradA[gi] = n; gradA[gi + 1] = 1; gradA[gi + 2] = 1; gradA[gi + 3] = col & 0xFF; gradA[gi + 4] = col >> 8;
    gradB[gi] = n; gradB[gi + 1] = 5; gradB[gi + 2] = 5; gradB[gi + 3] = col & 0xFF; gradB[gi + 4] = col >> 8;
    gi += 5;
}

/* the table for a window starting at screen line `top` (64 lines tall) */
void gradBuild(u8 top)
{
    u8 i, r, g, b, lines = top;
    gi = 0;
    while (lines)
    {
        i = lines > 127 ? 127 : lines;
        gradPut(i, TEXT_FILL_BGR);
        lines -= i;
    }
    for (i = 0; i < 32; i++) /* 5-bit channels: (8, 12, 25) at the top to (2, 3, 9) at the bottom */
    {
        r = 8 - (i * 6) / 31;
        g = 12 - (i * 9) / 31;
        b = 25 - (i * 16) / 31;
        gradPut(2, r | (g << 5) | ((u16)b << 10));
    }
    gradPut(1, TEXT_FILL_BGR);
    gradA[gi] = 0;
    gradB[gi] = 0;
    gradTop = top;
    gradAddrA = (u16)gradA;
    gradAddrB = (u16)gradB;
}

/* main loop: the table follows the window to the top or bottom of the screen */
void gradTick(void)
{
    if (boxState && gradTop != boxTop * 8) gradBuild(boxTop * 8);
}

/* from rcqVBlank, before the long copies: the channels on while a window is open, off when it closes.
   Stage 22c: they're only switched on inside VBlank, with a few lines to spare. HDMA sets its channels up at the top of
   the picture; switched on after that, they run on whatever their counters held, and wrote stray colours anywhere in
   CGRAM (boss rooms: the sprites' colours stayed wrong until the power was turned off). Too late: the next frame.
   Not vbFits: it says yes to anything while the screen's off, and HDMA runs then too. */
u16 vlineNow(void);
void textVBlank(void)
{
    u16 l;
    u8 want = (boxState && gradTop != 255) ? 0x0C : 0;
    if (want == hdmaText) return;
    if (want)
    {
        l = vlineNow();
        if (l < 225) return;
        if (l > 254) return;
    }
    hdmaText = want;
    if (want)
    {
        REG_DMAP(2) = 0x03; REG_BBAD(2) = 0x21; REG_A1TL(2) = gradAddrA & 0xFF; REG_A1TH(2) = gradAddrA >> 8; REG_A1B(2) = 0x7E;
        REG_DMAP(3) = 0x03; REG_BBAD(3) = 0x21; REG_A1TL(3) = gradAddrB & 0xFF; REG_A1TH(3) = gradAddrB >> 8; REG_A1B(3) = 0x7E;
    }
    REG_HDMAEN = hdmaLight | hdmaText | hdmaWater;
}

/* Stage 22c: off at once, for a screen about to load its colours. Its HDMA runs with the screen off too, and it moves
   CGRAM's address in the middle of a palette's DMA: the rest of the palette lands in the wrong places. (Leave the
   mask at 0 as well, so textVBlank doesn't put the light's channels back over a minigame or the album.) */
void gradOff(void)
{
    hdmaText = 0;
    REG_HDMAEN = 0;
}

void boxPut(u8 row, u8 col, u16 tile)
{
    boxMap[row * 32 + col] = tile | PRIO;
    boxDirty = 1;
}

void boxFillLines(void)
{
    u8 r, c;
    for (r = 2; r <= 6; r++)
        for (c = 2; c <= 29; c++)
            boxMap[r * 32 + c] = FILL | PRIO;
    boxDirty = 1;
}

void boxDrawFrame(void)
{
    u8 r, c;
    boxPut(0, 1, FRAME_TL);
    boxPut(0, 30, FRAME_TR);
    boxPut(7, 1, FRAME_BL);
    boxPut(7, 30, FRAME_BR);
    for (c = 2; c <= 29; c++)
    {
        boxPut(0, c, FRAME_T);
        boxPut(7, c, FRAME_B);
    }
    for (r = 1; r <= 6; r++)
    {
        boxPut(r, 1, FRAME_L);
        boxPut(r, 30, FRAME_R);
        for (c = 2; c <= 29; c++)
            boxPut(r, c, FILL);
    }
}

/* Open a text entry (title NUL, then pages): gold title, then typed-out pages. */
void openTextAt(u8 *p)
{
    sfx(SFX_TALK);
    u8 c;
    txt = langText(p);
    /* Keep the hero visible: box at the top when they stand low on screen. */
    boxTop = (SY(py) > 120) ? 0 : 20;
    boxDrawFrame();
    c = 2;
    while (*txt)
    {
        if (c <= 29)
            boxPut(1, c, FONT_GOLD + *txt - 32);
        c++;
        txt++;
    }
    txt++;
    boxLine = 0;
    boxCol = 0;
    boxState = BOX_TYPING;
}

/* Open text entry i of the current map. */
void openText(u8 i)
{
    u16 ofs;
    ofs = wld[WLD_TOFS + i * 2] | (wld[WLD_TOFS + i * 2 + 1] << 8);
    openTextAt(wld + ofs);
}

void drawShop(void);

void closeText(void)
{
    u16 i;
    if (cardReturn)
    {
        u8 r = cardReturn;
        cardReturn = 0;
        if (r == 2) drawJournal();
        else if (r == 3) drawQuests();
        else if (r == 4) drawBus();
        else if (r == 5) drawAwards();
        else drawCards();
        return;
    }
    if (shopReturn)
    {
        shopReturn = 0;
        drawShop();
        return;
    }
    for (i = 0; i < BOX_ROWS * 32; i++)
        boxMap[i] = 0;
    boxDirty = 1;
    boxState = BOX_CLOSED;
}

/* ---------- shops (Carytown Goods, the 17th Street Market) ---------- */

static void boxRaw(u8 row, u8 col, u8 *s, u16 font)
{
    while (*s && col <= 29)
    {
        boxPut(row, col, font + *s - 32);
        s++;
        col++;
    }
}

void boxText(u8 row, u8 col, u8 *s, u16 font)
{
    boxRaw(row, col, (u8 *)uiText((const char *)s), font);
}

/* text right-aligned so its last letter is at column `right` */
void boxTextRight(u8 row, u8 right, u8 *s, u16 font)
{
    u8 n = 0;
    s = (u8 *)uiText((const char *)s);
    while (s[n]) n++;
    boxRaw(row, right + 1 - n, s, font);
}

/* number right-aligned so its last digit is at column `right` */
void boxNum(u8 row, u8 right, u16 v)
{
    do
    {
        boxPut(row, right, FONT_WHITE + '0' + (v % 10) - 32);
        v /= 10;
        right--;
    } while (v);
}

u8 *shopItem(u8 j)
{
    return shopBase + SHOP_HEAD + j * SHOP_ITEM;
}

/* 0 buyable, 1 sold out, 2 locked (shows its lock text), 3 full */
u8 shopStatus(u8 j)
{
    u8 *it = shopItem(j);
    u8 kind = it[SHOP_NAME + SHOP_LOCK + 1], req = it[SHOP_NAME + SHOP_LOCK + 2], e;
    if (kind == SHOP_LOCKED) return 2;
    if (kind == SHOP_SEASON) return season() == 2 ? 0 : 2; /* stage 15d: summer only */
    if (kind == SHOP_NEEDS)
    {
        if (!hasItem(req)) return 2;
        e = it[SHOP_NAME + SHOP_LOCK + 3];
        if ((e == EFFECT_BALLS && balls >= capBalls) || (e == EFFECT_KEGS && powder >= capPowder) || (e == EFFECT_GINGER && bottleFull)) return 3;
        return 0;
    }
    if (req != 255 && !shopOwned[shopId][req]) return 2;
    if (kind == SHOP_ONCE && shopOwned[shopId][j]) return 1;
    if (it[SHOP_NAME + SHOP_LOCK + 3] == EFFECT_CARD && packSoldOut()) return 1;
    return 0;
}

void drawShop(void)
{
    u8 r, j, st;
    u8 *it;
    boxDrawFrame();
    boxText(1, 2, shopBase, FONT_GOLD);
    for (r = 0; r < 4; r++)
    {
        j = shopTop + r;
        if (j >= shopCount) break;
        it = shopItem(j);
        boxPut(2 + r, 2, j == shopCur ? FONT_GOLD + '>' - 32 : FILL);
        boxText(2 + r, 3, it, FONT_WHITE);
        st = shopStatus(j);
        if (st == 1) boxText(2 + r, 22, (u8 *)"SOLD OUT", FONT_GOLD);
        else if (st == 2) boxTextRight(2 + r, 29, it + SHOP_NAME, FONT_GOLD);
        else if (st == 3) boxTextRight(2 + r, 29, (u8 *)"FULL", FONT_GOLD);
        else boxNum(2 + r, 29, it[SHOP_NAME + SHOP_LOCK]);
    }
    boxText(6, 2, (u8 *)"A: BUY   B: LEAVE", FONT_GOLD);
    boxState = BOX_SHOP;
}

void openShop(u8 id)
{
    shopId = id;
    shopBase = shopsBin() + (id ? SHOP_OFS_MARKET : SHOP_OFS_SHOP);
    shopCount = shopBase[24];
    shopCur = 0;
    shopTop = 0;
    shopReturn = 0;
    boxTop = (SY(py) > 120) ? 0 : 20;
    drawShop();
}

void shopBuy(void)
{
    u8 *it = shopItem(shopCur);
    u8 st = shopStatus(shopCur), price = it[SHOP_NAME + SHOP_LOCK];
    u16 mo;
    shopReturn = 1;
    if (st)
    {
        openTextAt((u8 *)&sys_txt + (st == 1 ? TXT_SOLDOUT : st == 3 ? TXT_FULL : TXT_NOTYET));
        return;
    }
    if (coins < price)
    {
        openTextAt((u8 *)&sys_txt + TXT_NOCOINS);
        return;
    }
    coins -= price;
    if (shopOwned[shopId][shopCur] < 255) shopOwned[shopId][shopCur]++;
    if (it[SHOP_NAME + SHOP_LOCK + 3] == EFFECT_HEART && hpMax < 20)
    {
        hpMax += 2;
        hp = hpMax;
    }
    switch (it[SHOP_NAME + SHOP_LOCK + 3])
    {
    case EFFECT_BALLS:
        balls = balls + 10 > capBalls ? capBalls : balls + 10;
        break;
    case EFFECT_KEGS:
        powder = powder + 4 > capPowder ? capPowder : powder + 4;
        break;
    case EFFECT_GINGER:
        bottleFull = 1;
        break;
    case EFFECT_SATCHEL:
        capBalls = 50;
        capPowder = 16;
        break;
    case EFFECT_ROD:
        hasRod = 1;
        if (!eqItem) eqItem = ITEM_ROD;
        break;
    case EFFECT_CARD:
        gotPackCard(); /* says which card */
        return;
    case EFFECT_CAMERA:
        hasCamera = 1;
        if (!eqItem) eqItem = ITEM_CAMERA;
        break;
    case 10: foodN[0]++; break; /* stage 15c: the basket comes with a cupcake */
    case 11: foodN[0]++; break;
    case 12: ingr[0]++; break;
    case 13: ingr[1]++; break;
    case 14: ingr[2]++; break;
    case 15: foodN[3]++; break;
    case 16: ingr[3]++; break;
    }
    mo = it[SHOP_NAME + SHOP_LOCK + 4] | (it[SHOP_NAME + SHOP_LOCK + 5] << 8);
    openTextAt(shopsBin() + SHOP_MSGS + mo);
}

void updateShop(u16 pressed)
{
    if (pressed & KEY_UP && shopCur > 0)
    {
        shopCur--;
        sfx(SFX_MENU);
        if (shopCur < shopTop) shopTop = shopCur;
        drawShop();
    }
    else if (pressed & KEY_DOWN && shopCur + 1 < shopCount)
    {
        shopCur++;
        sfx(SFX_MENU);
        if (shopCur >= shopTop + 4) shopTop = shopCur - 3;
        drawShop();
    }
    else if (pressed & KEY_A)
        shopBuy();
    else if (pressed & KEY_B)
        closeText();
}

/* Reveal up to n characters, stopping at the end of a page or of the text. */
void typeChars(u8 n)
{
    u8 c;
    while (n)
    {
        c = *txt;
        if (c == 0)
        {
            boxState = BOX_END;
            return;
        }
        txt++;
        if (c == 0x0A)
        {
            boxLine++;
            boxCol = 0;
            continue;
        }
        if (c == 0x0C)
        {
            boxState = BOX_PAGE;
            return;
        }
        boxPut(2 + boxLine, 2 + boxCol, FONT_WHITE + c - 32);
        boxCol++;
        n--;
    }
}

/* The question at the end of a text: the answers on the lines below the title, > on the chosen one. */
void drawAsk(void)
{
    u8 i;
    boxFillLines();
    for (i = 0; i < askN; i++)
    {
        boxPut(3 + i, 2, i == askCur ? FONT_GOLD + '>' - 32 : FILL);
        boxText(3 + i, 3, (u8 *)askOpt[i], i == askCur ? FONT_GOLD : FONT_WHITE);
    }
    boxState = BOX_ASK;
}

void updateAsk(u16 pressed)
{
    if ((pressed & KEY_UP) && askCur > 0)
    {
        askCur--;
        sfx(SFX_MENU);
        drawAsk();
    }
    else if ((pressed & KEY_DOWN) && askCur + 1 < askN)
    {
        askCur++;
        sfx(SFX_MENU);
        drawAsk();
    }
    else if (pressed & KEY_A)
        askChoose(askCur);
    else if ((pressed & KEY_B) && askKind >= ASK_DOG)
        askChoose(255);
    else if ((pressed & KEY_B) && askKind != ASK_QUIZ)
        askChoose(1); /* not now */
}

void updateText(u16 pressed)
{
    if (boxState == BOX_ASK)
    {
        updateAsk(pressed);
        return;
    }
    if (boxState == 7) /* BOX_FISH: a line in the water */
    {
        fishUpdate(pressed);
        return;
    }
    if (boxState == 8) /* BOX_CARDS */
    {
        updateCards(pressed);
        return;
    }
    if (boxState == BOX_SHOP)
    {
        updateShop(pressed);
        return;
    }
    if (boxState == BOX_MENU)
    {
        updateMenu(pressed);
        return;
    }
    if (boxState == 9) /* stage 15a: the quest log, the journal, the bus map */
    {
        updateQuests(pressed);
        return;
    }
    if (boxState == 10)
    {
        updateJournal(pressed);
        return;
    }
    if (boxState == 11)
    {
        updateBus(pressed);
        return;
    }
    if (boxState == 12) /* stage 15d */
    {
        updateAwards(pressed);
        return;
    }
    if (boxState == BOX_TYPING)
    {
        typeChars((pressed & KEY_A) ? 255 : 1); /* A finishes the page at once */
        if (boxState == BOX_TYPING && *txt == 0)
            boxState = BOX_END;
    }
    else
    {
        /* blinking "more" marker in the corner */
        boxPut(6, 29, (frameCount & 16) ? FRAME_MORE : FILL);
        if (pressed & (KEY_A | KEY_B))
        {
            if (boxState == BOX_PAGE)
            {
                boxFillLines();
                boxLine = 0;
                boxCol = 0;
                boxState = BOX_TYPING;
            }
            else if (askKind)
                drawAsk();
            else
                closeText();
        }
    }
}

/* Call right after WaitForVBlank (or in forced blank): copy the box rows to VRAM. */
void flushText(void)
{
    if (!boxDirty)
        return;
    dmaCopyVram((u8 *)boxMap, VRAM_BG3_MAP + boxTop * 32, BOX_ROWS * 32 * 2);
    boxDirty = 0;
}

/* stage 15: the game loop's copy comes after every other VBlank job, and when those were busy (the map streaming in)
   it could run past the end of VBlank and lose the lower rows. Now it goes in halves, each only while VBlank lasts;
   whatever misses goes next frame. (Copying earlier in VBlank pushed the palettes past its end instead.) */
#define REG_HVBJOY (*(vuint8 *)0x4212)
void flushTextVB(void)
{
    if (!boxDirty)
        return;
    if (!vbFits(BOX_ROWS * 16 * 2)) return;
    dmaCopyVram((u8 *)boxMap, VRAM_BG3_MAP + boxTop * 32, BOX_ROWS * 16 * 2);
    if (!vbFits(BOX_ROWS * 16 * 2)) return; /* the second half next frame (boxDirty stays set: the first goes again too) */
    dmaCopyVram((u8 *)boxMap + BOX_ROWS * 16 * 2, VRAM_BG3_MAP + boxTop * 32 + BOX_ROWS * 16, BOX_ROWS * 16 * 2);
    boxDirty = 0;
}

/* ---------- maps ---------- */

/* Called by the generated rcqLoadMap(), during forced blank. */
u16 cellAddr(u8 cx, u8 cy)
{
    return VRAM_BG1_MAP + ((cy >> 5) * 2 + (cx >> 5)) * 1024 + (cy & 31) * 32 + (cx & 31);
}

u8 *chestRec(u8 k)
{
    return chests + 1 + k * 23;
}

/* A cell changes to another of its metatiles (stage 13): w points at the metatile's number (the converter keeps
   8 bytes a swap, so the records' layout didn't change). The stream copies its tiles when the cell is loaded. */
void queuePatch(u8 tx, u8 ty, u8 *w, u8 now)
{
    (void)now;
    streamCell(tx, ty, w[0] | (w[1] << 8));
}

/* Queue (or, during forced blank, write now) the opened-chest tiles for chest k. */
void chestTiles(u8 k, u8 now)
{
    u8 *r = chestRec(k);
    queuePatch(r[0], r[1], r + 15, now);
    if (now) flushText();
}

/* The paddle reached (x, y): cut a bush there (web cutAt), maybe dropping a coin or heart. */
void cutAt(s16 x, s16 y)
{
    u8 tx, ty, k, r;
    u8 *b;
    if (x < 0 || y < 0 || x >= MAP_PX_W || y >= MAP_PX_H) return;
    tx = x >> 4;
    ty = y >> 4;
    if (colRam[ty * COL_STRIDE + tx] != CELL_BUSH) return;
    colRam[ty * COL_STRIDE + tx] = 0;
    burst(tx * 16 + 8, ty * 16 + 8, 8, FX_LEAF); /* stage 15b: leaves */
    for (k = 0; k < bushes[0]; k++)
    {
        b = bushes + 1 + k * 10;
        if (b[0] == tx && b[1] == ty)
        {
            queuePatch(tx, ty, b + 2, 0);
            break;
        }
    }
    r = rnd() % 10;
    if (r < 2) dropKind(tx * 16 + 8, ty * 16 + 8, 1);
    else if (r < 3) dropKind(tx * 16 + 8, ty * 16 + 8, 2);
}

void rcqUpload(u8 *ts0, u8 *ts1, u8 *meta, u8 *grid, u8 *pal, u8 *col, u8 *w, u8 *och, u8 *opl, u8 *ene, u8 *xtr)
{
    u8 k, gid;
    u16 n;
    u8 *rec;
    /* stage 13: the map streams (src/stream.c); the camera's first view is loaded by updateCamera */
    streamInit(ts0, ts1, meta, grid, xtr[0], xtr[1]);
    dmaCopyCGram(pal, 0, 8 * 16 * 2);
    /* stage 12: people are 16x32 and streamed like the hero; here, while the screen is off, each one's first frame */
    /* the enemies, two frames each (stage 12): OBJ tiles 64-127, which the minigames borrow, so with every map */
    dmaCopyVram(&enemy_chr, VRAM_OBJ_CHR + 64 * 16, (&enemy_chrend - &enemy_chr));
    npcChr = och;
    for (k = 0; k < MAX_NPCS; k++)
    {
        dmaCopyVram(och + k * NPC_BYTES, VRAM_OBJ_NPC + k * 4 * 16, 128);
        dmaCopyVram(och + k * NPC_BYTES + 128, VRAM_OBJ_NPC + (16 + k * 4) * 16, 128);
        npcShown[k] = 0;
    }
    npcPend = 0;
    dmaCopyCGram(opl, 128 + 16, MAX_NPCS * 16 * 2);
    colGrid = col;
    wld = w;
    mapW = xtr[0];
    if (mapW != 32) riding = 0; /* the bike stays outside */
    mapH = xtr[1];
    doors = xtr + 2;
    chests = doors + 1 + doors[0] * 4;
    bushes = chests + 1 + chests[0] * 23;
    rec = bushes + 1 + bushes[0] * 10;
    roomArea = rec[0];
    roomSolve = rec[1];
    roomBoss = rec[2];
    roomEntry = rec[3] & 1;
    roomReward = rec[3] >> 4;
    dynPtr = rec + 4;
    rec = dynPtr + 1;
    for (k = 0; k < dynPtr[0]; k++)
        rec += 4 + rec[2] * 10;
    stairsPtr = rec;
    brazPtr = stairsPtr + 1 + stairsPtr[0] * 10;
    pickPtr = brazPtr + 1 + brazPtr[0] * 10;
    blkPtr = pickPtr + 1 + pickPtr[0] * 6;
    for (n = 0; n < COL_STRIDE * 22; n++)
        colRam[n] = col[n];
    colGrid = colRam;
    fxWater();

    npcCount = wld[WLD_NNPC];
    for (k = 0; k < npcCount; k++)
    {
        rec = wld + WLD_NPCS + k * NPC_REC;
        npcX[k] = rec[0] * 16 + 8;
        npcY[k] = rec[1] * 16 + 8;
        npcDir[k] = 0;
        npcTalk[k] = 0;
    }
    combatLoad(ene);
    dungeonLoad();
    lifeLoad();
    homeLoad(); /* stage 15c */
    calendarLoad(); /* stage 15d */
}

/* solidAt: src/collide.asm (stage 13e) */

u8 blocked(s16 x, s16 y)
{
    u8 k;
    if (boxSolid(x, y)) return 1;
    /* push blocks */
    if (blkN && (blockAtCell((x - HALF) >> 4, (y - HALF) >> 4) != 255 || blockAtCell((x + HALF) >> 4, (y - HALF) >> 4) != 255 ||
        blockAtCell((x - HALF) >> 4, (y + HALF) >> 4) != 255 || blockAtCell((x + HALF) >> 4, (y + HALF) >> 4) != 255))
        return 1;
    for (k = 0; k < npcCount; k++)
        if (ABS(x - npcX[k]) < 12 && ABS(y - npcY[k]) < 12)
            return 1;
    /* cars and the bus (never trap you if one is already on top of you) */
    if (carHit(x, y) && !carHit(px, py)) return 1;
    return 0;
}

/* Find an open spot near the player, so arrivals never land inside a wall. */
void settle(void)
{
    s16 r, dx, dy;
    if (!blocked(px, py)) return;
    for (r = 16; r < 256; r += 16)
        for (dy = -r; dy <= r; dy += 16)
            for (dx = -r; dx <= r; dx += 16)
                if (!blocked(px + dx, py + dy))
                {
                    px += dx;
                    py += dy;
                    return;
                }
}

/* Stage 13: the screen shows the map at double size, so the camera (in the game's 16 px-cell pixels) spans
   half the screen: 128 x 112. The main loop's streamUpdate, once a picture, loads the edges, keeps the camera
   inside what's loaded, and sets the scroll for the next VBlank. */
void updateCamera(void)
{
    u8 pan = bossPan();
    s16 tx, ty;
    camX = px - SCREEN_W / 4;
    camY = py - SCREEN_H / 4;
    if (camX > MAP_PX_W - SCREEN_W / 2) camX = MAP_PX_W - SCREEN_W / 2;
    if (camY > MAP_PX_H - SCREEN_H / 2) camY = MAP_PX_H - SCREEN_H / 2;
    if (camX < 0) camX = 0;
    if (camY < 0) camY = 0;
    if (pan)
    { /* stage 24: over to a boss as it comes in (the stream's camInside still keeps it where the map's loaded) */
        tx = (bossX >> 4) - SCREEN_W / 4;
        ty = (bossY >> 4) - 72 - (bossType == 5 ? bossZ : 0);
        if (tx > MAP_PX_W - SCREEN_W / 2) tx = MAP_PX_W - SCREEN_W / 2;
        if (ty > MAP_PX_H - SCREEN_H / 2) ty = MAP_PX_H - SCREEN_H / 2;
        if (tx < 0) tx = 0;
        if (ty < 0) ty = 0;
        camX += (s16)((tx - camX) * pan) >> 5;
        camY += (s16)((ty - camY) * pan) >> 5;
    }
    if (!sLive) streamFull();
}

static const u8 walkFrame[4] = {0, 1, 0, 2}; /* stand, step, stand, the other step */

/* Stage 12: each person on the map has a 16x32 slot in VRAM (OBJ tiles 32+4k and 48+4k) holding the frame on
   show. A changed frame waits its turn: one person's frame is copied a VBlank, by npcVBlank. */
void npcVBlank(void)
{
    if (!npcPend) return;
    if (!vbFits(256)) return;
    dmaCopyVram(npcSrc, npcDst, 128);
    dmaCopyVram(npcSrc + 128, npcDst + 16 * 16, 128);
    npcPend = 0;
}

extern s8 npcVx[], npcVy[];

void drawNpcs(void)
{
    u8 k, f, flip;
    s16 sx, sy;
    for (k = 0; k < MAX_NPCS; k++)
    {
        if (k >= npcCount)
        {
            sprHide(OAM_NPCS + k);
            sprHide(OAM_NPCTOP + k);
            continue;
        }
        sx = SX(npcX[k]) - 8;
        sy = SY(npcY[k]) - 2; /* (stage 13: feet on the cell's bottom edge) */
        if (sx < -16 || sx > SCREEN_W || sy < -16 || sy > SCREEN_H + 16)
        {
            sprHide(OAM_NPCS + k);
            sprHide(OAM_NPCTOP + k);
            continue;
        }
        f = npcDir[k] == 0 ? 0 : npcDir[k] == 1 ? 3 : 6;
        if ((npcVx[k] || npcVy[k]) && !boxState) f += walkFrame[(frameCount >> 3) & 3];
        if (f != npcShown[k] && !npcPend)
        {
            npcShown[k] = f;
            npcSrc = npcChr + k * NPC_BYTES + (u16)f * 256;
            npcDst = VRAM_OBJ_NPC + k * 4 * 16;
            npcPend = 1;
        }
        flip = npcDir[k] == 2;
        sprPair(OAM_NPCTOP + k, OAM_NPCS + k, sx, sy, 32 + k * 4, (flip << 6) | (2 << 4) | ((k + 1) << 1));
    }
}

u8 fainted; /* (respawn: the screen breaks up too) */
void enterMap(u8 i)
{
    u8 b, mos = fainted;
    /* stage 18: in or out of a door (or after a faint) the map breaks into bigger and bigger blocks as it fades,
       and comes back the same way; a walk from one neighbourhood to the next just fades */
    if (owIdx[curMap] == 255) mos = 1;
    if (owIdx[i] == 255) mos = 1;
    fainted = 0;
    hudHp = 255;      /* (a minigame or the album hid every sprite: the whole HUD is drawn again) */
    hudEq = 255;
    hudEqY = 255;
    for (b = 14; b > 0; b--)
    {
        setBrightness(b);
        if (mos) mosWant = ((15 - b) << 4) | 3;
        WaitForVBlank();
    }
    setBrightness(0); /* forced blank: safe to DMA into VRAM */
    if (m7On) rideEnd();
    kt = 0;           /* a hit taken at the edge doesn't carry you back across it */
    lastCell = 0xFFFF;
    dash = 0;
    curMap = i;
    fxReset();
    if (owIdx[i] != 255) roomFlags[i] |= ROOM_SEEN; /* stage 15a: the bus can take you back */
    rcqLoadMap(i);
    settle();
    updateCamera();
    drawHero();
    drawNpcs();
    lifeDraw();
    combatDraw();
    saveGame(); /* every arrival is a save, like the web game's autosave */
    WaitForVBlank();
    songForMap();
    for (b = 1; b <= 15; b++)
    {
        setBrightness(b);
        if (mos) mosWant = b == 15 ? 0 : ((15 - b) << 4) | 3;
        WaitForVBlank();
    }
    dungeonEntered();
}

/* Stage 12: the hero is 16x32, two 16x16 sprites (the head in OAM_HEROTOP). Only the frame on show is in VRAM,
   OBJ tiles 0-3 and 16-19: when it changes, heroVBlank copies the new one from ROM at the start of the next VBlank. */
u8 heroShown, heroPend;
u8 *heroSrc;

void heroFrame(u8 f)
{
    if (f == heroShown) return;
    heroShown = f;
    heroSrc = (u8 *)&hero_chr + (u16)f * 256;
    heroPend = 1;
}

/* Stage 12: animated tiles (water, flames). The converter puts a map's animated tiles last in its tile set and
   their four frames in ROM; every ANIM_RATE frames the next frame is copied over them, 32 tiles a VBlank. */
#define ANIM_RATE 10
#define ANIM_CHUNK 32
u8 *animData;
u16 animFirst, animCount, animDone;
u8 animFrame, animTimer, animPend;
u8 *animSrc;
u16 animDst, animLen;

void rcqAnim(u8 *frames, u16 first, u16 count)
{
    animData = frames;
    animFirst = streamPin(first, count); /* stage 13: the animated tiles' own VRAM slots, at the top */
    roomVisual();                        /* stage 15c: the room's changes, on the fresh grid */
    bossBgLoad();                        /* stage 13e: a boss's tiles take cache slots too */
    pumpLoad();                          /* stage 23: and the Pump Hall's water */
    animCount = count;
    animDone = count; /* frame 0 came with the map */
    animFrame = animTimer = animPend = 0;
}

/* off while the background holds something else (minigames, the album, the title) */
void animStop(void)
{
    animCount = 0;
    animPend = 0;
    streamStop();
}

void animTick(void)
{
    u16 n;
    if (!animCount || animPend) return;
    if (animDone >= animCount)
    {
        if (++animTimer < ANIM_RATE) return;
        animTimer = 0;
        animFrame = (animFrame + 1) & 3;
        animDone = 0;
    }
    n = animCount - animDone;
    if (n > ANIM_CHUNK) n = ANIM_CHUNK;
    animSrc = animData + ((u16)animFrame * animCount + animDone) * 32;
    animDst = VRAM_BG1_CHR + (animFirst + animDone) * 16;
    animLen = n * 32;
    animDone += n;
    animPend = 1;
}

void animVBlank(void)
{
    if (!animPend) return;
    if (!vbFits(animLen)) return; /* (next VBlank) */
    dmaCopyVram(animSrc, animDst, animLen);
    animPend = 0;
}

/* from rcqVBlank (only scalars and pointers here: the data bank is not ours) */
void heroVBlank(void)
{
    if (!heroPend) return;
    if (!vbFits(256)) return;
    dmaCopyVram(heroSrc, VRAM_OBJ_CHR, 128);
    dmaCopyVram(heroSrc + 128, VRAM_OBJ_CHR + 16 * 16, 128);
    heroPend = 0;
}

void drawHero(void)
{
    u8 flip = heroDir == 2; /* the side frames face right */
    if (atk || spin) heroFrame(9 + (heroDir == 0 ? 0 : heroDir == 1 ? 1 : 2)); /* stage 15b: the swing poses */
    else heroFrame((heroDir == 0 ? 0 : heroDir == 1 ? 3 : 6) + walkFrame[(step >> 3) & 3]);
    flip = SY(py) > 240 || SY(py) < -32 ? 2 : flip; /* stage 24: off the screen while the camera's at a boss: a sprite's line wraps at 256, so it'd show at the top */
    if ((inv & 4) || flip == 2)
    {
        sprHide(OAM_HERO); /* blink while invincible */
        sprHide(OAM_HEROTOP);
        return;
    }
    sprPair(OAM_HEROTOP, OAM_HERO, SX(px) - 8, SY(py) - 2, 0, (flip << 6) | (3 << 4));
}

/* Walking off an edge moves to the neighboring neighborhood, if there is one. */
void checkExits(void)
{
    u8 n;
    if (px < HALF)
    {
        n = nbW[curMap];
        if (n != 255) { px = MAP_PX_W - HALF - 2; enterMap(n); }
        else px = HALF;
    }
    else if (px > MAP_PX_W - HALF - 1)
    {
        n = nbE[curMap];
        if (n != 255) { px = HALF + 2; enterMap(n); }
        else px = MAP_PX_W - HALF - 1;
    }
    if (py < HALF)
    {
        n = nbN[curMap];
        if (n != 255) { py = MAP_PX_H - HALF - 2; enterMap(n); }
        else py = HALF;
    }
    else if (py > MAP_PX_H - HALF - 1)
    {
        n = nbS[curMap];
        if (n != 255) { py = HALF + 2; enterMap(n); }
        else py = MAP_PX_H - HALF - 1;
    }
}

/* A button: talk to whoever is in front, or read what is there. Returns 1 if it did. */
u8 interact(void)
{
    s16 fx = px, fy = py;
    u8 k, t;
    u8 *rec;
    if (heroDir == 0) fy += 14;
    else if (heroDir == 1) fy -= 14;
    else if (heroDir == 2) fx -= 14;
    else fx += 14;
    /* across a shop counter, reach the person behind it (web: front(30)) */
    if (fx >= 0 && fy >= 0 && fx < MAP_PX_W && fy < MAP_PX_H && colGrid[(fy >> 4) * COL_STRIDE + (fx >> 4)] == CELL_COUNTER)
    {
        fx = px + (fx - px) * 30 / 14;
        fy = py + (fy - py) * 30 / 14;
    }
    if (pumpInteract(fx, fy)) return 1; /* stage 23 */
    if (homeInteract(fx, fy)) return 1; /* stage 15c: the bed, the stove, the mail, the shelf, the piano */
    for (k = 0; k < npcCount; k++)
        if (ABS(fx - npcX[k]) < 13 && ABS(fy - npcY[k]) < 13)
        {
            rec = wld + WLD_NPCS + k * NPC_REC;
            npcDir[k] = heroDir == 0 ? 1 : heroDir == 1 ? 0 : heroDir == 2 ? 3 : 2;
            if (rec[5])
            {
                openShop(rec[5] - 1);
                return 1;
            }
            if (rec[8] >= 20 && rec[8] != 255 && specialTalk(rec)) return 1; /* stage 15c */
            /* the bateau: the river historian, once you bring the oar, the pole and the tiller */
            if (rec[8] == 7)
            {
                if (bateauDone)
                {
                    openText(rec[9] + 1);
                    return 1;
                }
                if (parts >= 3)
                {
                    bateauDone = 1;
                    hasLure = 1;
                    coins = coins + 50 > 999 ? 999 : coins + 50;
                    if (hpMax < 20) hpMax += 2; /* the heart charm */
                    hp = hpMax;
                    sfx(SFX_JING);
                    openText(rec[9]);
                    return 1;
                }
            }
            /* the frog count: the naturalist in Byrd Park, with five frogs */
            else if (rec[8] == 9 && (frogsDone || frogs >= 5))
            {
                if (frogsDone)
                {
                    openText(rec[9] + 1);
                    return 1;
                }
                frogsDone = 1;
                coins = coins + 40 > 999 ? 999 : coins + 40;
                cards |= 1 << CARD_MAYMONT;
                sfx(SFX_JING);
                openText(rec[9]);
                return 1;
            }
            /* the trading quest: melon -> sheet music -> river map -> kayak */
            else if (rec[8] == 5)
            {
                if (hasBib && !hasShoes)
                {
                    openText(rec[9]);
                    gotItem(ITEM_SHOES);
                    return 1;
                }
            }
            else if (rec[8] != 255 && ((rec[8] == 0 && !tradeItem && !hasKayak && !melonTaken) || (rec[8] && tradeItem == rec[8])))
            {
                openText(rec[9]);
                if (rec[10] == 4)
                {
                    hasKayak = 1;
                    tradeItem = 0;
                }
                else tradeItem = rec[10];
                if (rec[10] == 1) melonTaken = 1;
                return 1;
            }
            /* the Brewer tops up your hearts, and refills an empty bottle; the Ballplayer refills your balls */
            if (rec[7] == ITEM_BOTTLE) hp = hpMax;
            if (rec[11] != 255 && rec[7] && hasItem(rec[7]))
            {
                if (rec[7] == ITEM_BOTTLE && !bottleFull)
                {
                    bottleFull = 1;
                    openText(rec[11]);
                    return 1;
                }
                if (rec[7] == ITEM_BALLS && balls < 10)
                {
                    balls = 10;
                    openText(rec[11]);
                    return 1;
                }
            }
            /* someone with a minigame (the Ballplayer once you've won his challenge; the Trail Cyclist once
               he's given you the bike) */
            if (rec[13] && !(rec[7] && !hasItem(rec[7])) && (!rec[12] || (pins & (1 << (rec[12] - 1)))))
            {
                miniOffer(rec[13], rec[14]);
                return 1;
            }
            /* someone with a challenge: after anything they have to give you, and between their other lines */
            if (rec[12] && !(rec[7] && !hasItem(rec[7])) && !chalOn && npcTalk[k] >= rec[3])
            {
                npcTalk[k] = 0;
                chalOffer(rec[12] - 1);
                return 1;
            }
            if (!rec[3]) return 1; /* nothing else to say (mid-challenge) */
            /* someone handing you something (the Archivist's Gas Lantern) */
            if (rec[7] && !hasItem(rec[7]))
                npcTalk[k] = rec[6];
            openText(rec[2] + npcTalk[k]);
            if (rec[7] && npcTalk[k] == rec[6] && !hasItem(rec[7]))
                gotItem(rec[7]);
            npcTalk[k]++;
            if (npcTalk[k] >= rec[3] && !rec[12]) npcTalk[k] = 0; /* (a challenge-giver offers it next) */
            return 1;
        }
    if (fx < 0 || fy < 0 || fx >= MAP_PX_W || fy >= MAP_PX_H)
        return 0;
    for (k = 0; k < chests[0]; k++)
    {
        rec = chestRec(k);
        if (rec[0] == (fx >> 4) && rec[1] == (fy >> 4))
        {
            t = rec[2];
            if (chestOpen[t >> 3] & (1 << (t & 7)))
                return 0; /* already open: swing instead */
            chestOpen[t >> 3] |= 1 << (t & 7);
            sfx(SFX_JING);
            if (rec[3] == 0)
            {
                coins += rec[4];
                if (coins > 999) coins = 999;
            }
            else if (rec[3] == 1 && hpMax < 20)
            {
                hpMax += 2;
                hp = hpMax;
            }
            else if (rec[3] == EFFECT_KEY)
                keys[roomArea]++;
            else if (rec[3] == EFFECT_ITEM)
                gotItem(rec[4]);
            else if (rec[3] == EFFECT_PIECE)
            {
                chestTiles(k, 0);
                gotPiece();
                return 1;
            }
            chestTiles(k, 0);
            openText(rec[5]);
            return 1;
        }
    }
    if (tryUnlock(fx, fy) == 2)
    {
        openTextAt((u8 *)&sys_txt + TXT_LOCKED);
        return 1;
    }
    /* the Mural Hunt: A at a mural you haven't found yet */
    if (chalAt(CH_TAG, fx, fy)) return 1;
    t = wld[WLD_GRID + (fy >> 4) * COL_STRIDE + (fx >> 4)];
    if (!t)
        return 0;
    loreMark(t - 1);
    /* Stone House pinball: one coin a game */
    for (k = 0; k < ARCADE_N; k++)
        if (arcadeAt[k * 2] == curMap && arcadeAt[k * 2 + 1] == t - 1)
        {
            miniOffer(MINI_PIN, t - 1);
            askOpt[0] = "PLAY (1 COIN)";
            askOpt[1] = "WALK AWAY";
            return 1;
        }
    openText(t - 1);
    return 1;
}

/* Step onto a door: go in, or get turned back with a message. */
void useDoor(u8 tx, u8 ty)
{
    u8 k;
    u8 *d;
    for (k = 0; k < doors[0]; k++)
    {
        d = doors + 1 + k * 4;
        if (d[0] != tx || d[1] != ty) continue;
        if (d[2] != 255 && (d[3] == DOOR_OPEN || (d[3] == DOOR_CARKEY && hasCarkey) || (d[3] == DOOR_KEYSTONES && keystones == 15)))
        {
            retMap = curMap;
            retX = tx;
            retY = ty + 1;
            px = 128;
            py = 8 * 16 + 6;
            heroDir = 1;
            enterMap(d[2]);
            if (roomArea) dentMap = d[2];
            return;
        }
        px = tx * 16 + 8;
        py = (ty + 1) * 16 + 8;
        heroDir = 0;
        updateCamera();
        openTextAt((u8 *)&sys_txt + (d[3] == DOOR_KEYSTONES ? TXT_KEYSTONES : d[3] == DOOR_CARKEY ? TXT_CARKEY : TXT_LATER));
        return;
    }
}

/* Doors and the way out of interiors are checked under the hero's feet. */
u16 lastCell = 0xFFFF; /* doors and exits fire when you step onto them, not while knocked onto one */
u16 lastPad;
extern u16 padSeen;
extern void rcqNmi(void);

void checkCells(void)
{
    u8 c, m;
    u16 at;
    if (px < 0 || py < 0 || px >= MAP_PX_W || py >= MAP_PX_H) return;
    at = (py >> 4) * COL_STRIDE + (px >> 4);
    if (at == lastCell) return;
    lastCell = at;
    c = colGrid[at];
    if (c == CELL_DOOR)
        useDoor(px >> 4, py >> 4);
    else if (c == CELL_EXIT && retMap != 255)
    {
        px = retX * 16 + 8;
        py = retY * 16 + 8;
        heroDir = 0;
        m = retMap;
        retMap = 255;
        dentMap = 255;
        enterMap(m);
    }
}

/* After "The fog takes you...": wake by the fountain in Capitol Square (web: 7,8 facing left). */
/* stage 15d: everything that's progress back to a new game's (New Game+), as at power-on */
void resetProgress(void)
{
    u8 i;
    retMap = 255;
    for (i = 0; i < sizeof(chestOpen); i++) chestOpen[i] = 0;
    for (i = 0; i < MAX_SHOP_ITEMS; i++)
    {
        shopOwned[0][i] = 0;
        shopOwned[1][i] = 0;
    }
    lightInit();
    weatherInit();
    combatInit();
    dungeonInit();
    gearInit();
    playMin = 0;
}

void respawn(void)
{
    if (rushOn)
    {
        rushDied(); /* stage 15d */
        return;
    }
    dying = 0;
    fainted = 1;
    hp = hpMax;
    inv = 60;
    if (dentMap != 255)
    {
        /* "You come to at the entrance." */
        px = 128;
        py = 8 * 16 + 6;
        heroDir = 1;
        enterMap(dentMap);
        return;
    }
    retMap = 255;
    px = 7 * 16 + 8;
    py = 8 * 16 + 8;
    heroDir = 2;
    enterMap(MAP_CAPITOL);
}

void rcqClearRam(void);
extern u8 snes_mouse, snes_sscope;
#ifdef PROFILE
void profMarkA(u8 k);
void profMark(u8 k) { profMarkA(k); }
#define PROF(k) { if (PROFSET & (1UL << (k))) profMarkA(k); }
#else
#define PROF(k)
#endif
extern u16 dayClock;
int main(void)
{
    static u16 lastVbc;
    static u8 reps, rep, repMap;
    static u8 slowN, fastN, slowTry; /* (see the main loop) */
    u16 pad, pressed, i;
    s16 dx, dy, spd;
    u8 b, cont;

    rcqClearRam(); /* every variable starts at zero, whatever the RAM held at power-on (src/ramclear.asm) */
    consoleInit();
    snes_mouse = 0; /* the library never clears these two: set, its VBlank reads a mouse or a Super Scope */
    snes_sscope = 0;
    setMode(BG_MODE1, BG3_MODE1_PRIORITY_HIGH);
    bgSetGfxPtr(0, VRAM_BG1_CHR);
    bgSetMapPtr(0, VRAM_BG1_MAP, SC_64x64);
    bgSetGfxPtr(2, VRAM_BG3_CHR);
    bgSetMapPtr(2, VRAM_BG3_MAP, SC_32x32);
    bgSetDisable(1);

    /* 8x8 small sprites for the HUD and pickups, 16x16 large for everyone else */
    /* the hero's first frame goes in with his palette; heroFrame streams the rest */
    oamInitGfxSet(&hero_chr, 128, &hero_pal, (&hero_palend - &hero_pal), 0, VRAM_OBJ_CHR, OBJ_SIZE8_L16);
    heroShown = 255;
    heroPend = 0;
    for (i = 0; i < 128; i++)
    {
        oamShown[i] = 1;
        sprHide(i);
    }

    /* RAM is not cleared at power-on: set every variable before use. */
    heroDir = 0;
    step = 0;
    mapW = 32;
    mapH = 22;
    frameCount = 0;
    npcCount = 0;
    boxState = BOX_CLOSED;
    boxDirty = 0;
    boxTop = 20;
    boxLine = 0;
    boxCol = 0;
    retMap = 255;
    patchCount = 0;
    shopReturn = 0;
    for (i = 0; i < sizeof(chestOpen); i++)
        chestOpen[i] = 0;
    for (i = 0; i < MAX_SHOP_ITEMS; i++)
    {
        shopOwned[0][i] = 0;
        shopOwned[1][i] = 0;
    }
    audioInit();
    lightInit();
    weatherInit();
    combatInit();
    dungeonInit();
    gearInit();
    setBrightness(0); /* forced blank while loading */

    /* Enemies, the paddle and the HUD: OBJ tiles 128-255, sprite palettes 5-7. */
    dmaCopyVram(&combat_chr, VRAM_OBJ_CHR + 128 * 16, (&combat_chrend - &combat_chr));
    dmaCopyCGram(&combat_pal, 128 + 5 * 16, 3 * 16 * 2);
    /* items (kegs, icons, keystones, heart containers, explosions): second OBJ name table, tile 256 */
    dmaCopyVram(&items_chr, VRAM_OBJ_CHR + 0x1000, (&items_chrend - &items_chr));

    /* Font, and an empty text layer. */
    dmaCopyVram(&font_chr, VRAM_BG3_CHR, (&font_chrend - &font_chr));
    for (i = 0; i < BOX_ROWS * 32; i++)
        boxMap[i] = 0;
    for (i = 0; i < 4; i++)
        dmaCopyVram((u8 *)boxMap, VRAM_BG3_MAP + i * BOX_ROWS * 32, BOX_ROWS * 32 * 2);
    bgSetScroll(2, 0, 0);

    /* the title screen: continue a saved game, or name a new hero */
    saveInit();
    langLoad();
    nmiSet(rcqNmi); /* every VBlank: catch taps in long frames */
    padSeen = 0;
    cont = runTitle();
    setBrightness(0);
    for (i = 0; i < 4; i++)
        dmaCopyVram((u8 *)boxMap, VRAM_BG3_MAP + i * BOX_ROWS * 32, BOX_ROWS * 32 * 2);
    lightDirty = 1;

    if (!cont)
    {
        curMap = MAP_START;
        px = MAP_PX_W / 2; /* the middle of the Fan */
        py = MAP_PX_H / 2;
    }
    if (owIdx[curMap] != 255) roomFlags[curMap] |= ROOM_SEEN;
    rcqLoadMap(curMap);
    settle();
    updateCamera();
    drawHero();
    drawNpcs();
    combatDraw();
    hudDraw();
    songForMap();
    WaitForVBlank();
    for (spd = 1; spd <= 15; spd++)
    {
        setBrightness(spd);
        WaitForVBlank();
    }

    saveGame(); /* the slot is yours from the start */
    if (!cont) openIntro();
    else dungeonEntered();
    padSeen = 0;
    lastPad = 0xFFFF; /* nothing held at the start counts as a press */
    slowN = fastN = 0;
    slowTry = 8;
    while (1)
    {
        frameCount++;
#ifdef VRAMCHK
        { extern u16 snes_vblank_count; static u16 lastVb; extern u16 lagN, lagMax, loopN; u16 d = snes_vblank_count - lastVb; lastVb = snes_vblank_count; loopN++; if (d > 1) { lagN += d - 1; if (d > lagMax) lagMax = d; } }
#endif
        PROF(0);
        /* stage 16: how many frames this loop stands for. A busy frame runs past 1/60 s and the next starts a
           frame late; the game's own clock (walking, enemies, cars, timers) then steps once more, so it keeps its
           speed and only the picture drops a frame. (At most two: a long stop, a map load, isn't caught up.) */
        reps = (u8)(snes_vblank_count - lastVbc);
        lastVbc = snes_vblank_count;
        if (reps < 1) reps = 1;
        if (reps > 2) reps = 2;
        fxLate = reps > 1;
        playTick();
        if (reps > 1) playTick();
        /* stage 17: two steps in one picture can be more work than a frame when one step isn't, and then the game
           would stay at 30 pictures a second after a single slow frame. So after a run of slow ones, one picture
           does a single step (the game loses a frame): if that fits, it's back to 60. If not, the next try comes
           twice as late, up to 64 pictures, so a street that's really too busy loses under 1% of its speed. */
        if (reps < 2)
        {
            slowN = 0;
            if (++fastN >= 8)
            {
                fastN = 8;
                slowTry = 8;
            }
        }
        else
        {
            fastN = 0;
            if (++slowN >= slowTry)
            {
                slowN = 0;
                reps = 1;
                if (slowTry < 64) slowTry <<= 1;
            }
        }
        animTick();
        gradTick();
        /* new presses since our last look (not padsDown, which only holds a press for one frame:
           when a busy frame runs long, that press would be lost) */
        pad = padsCurrent(0);
        /* a tap that came and went during a long frame still counts (src/padnmi.asm) */
        pressed = (pad | padSeen) & ~lastPad;
        padSeen = 0;
        lastPad = pad;

        if (boxState != BOX_CLOSED)
        {
            updateText(pressed);
            step = 0;
            if (boxState == BOX_CLOSED && endingPending)
            {
                endingPending = 0;
                runEnding();
            }
            if (boxState == BOX_CLOSED && dying)
            {
                WaitForVBlank();
                flushText();
                respawn();
            }
        }
        else if ((pressed & KEY_A) && !heroBusy() && !charging && interact())
        {
            step = 0;
        }
        else if (curSong == SONG_BOSS && !bossOn && !endingPending)
        {
            songForMap(); /* the boss is down and its last words are read: back to this place's song */
        }
        else if ((pressed & KEY_START) && !heroBusy() && !charging && !dying)
        {
            openMenu();
            step = 0;
        }
        else if ((pressed & KEY_X) && !heroBusy() && !charging && !dying && busKey())
        {
            step = 0; /* stage 18 */
        }
        else for (rep = 0; rep < reps; rep++)
        {
            if (rep)
            { /* the frame that was missed: no new presses, the clock one on */
                if (boxState != BOX_CLOSED || dying || curMap != repMap) break;
                pressed = 0;
                frameCount++;
                if (boxState != BOX_MENU) dayClock++;
                rushTick();
            }
            repMap = curMap;
            if (bossIn)
            { /* stage 24: a boss is coming in: the hero only watches */
                pad = 0;
                pressed = 0;
            }
        PROF(1);
            combatUpdate(pad, pressed);
        PROF(2);
            dungeonUpdate();
        PROF(3);
            lifeUpdate();
            dogStep();
        PROF(4);
            chalUpdate();
            frogTick();
            dx = 0;
            dy = 0;
            /* 1.5 px per frame like the web game's walk; slower while charging a spin */
        PROF(5);
            spd = (frameCount & 1) ? 2 : 1;
            if (charging) spd = (frameCount % 5) ? 1 : 0;
            if (riding || zoomT) spd = 2; /* (stage 15c: a cupcake's spring) */
            updDash();
            updBalls();
            if (!heroBusy() && !dying)
            {
                if (pad & KEY_UP) { dy = -spd; if (!charging) heroDir = 1; }
                else if (pad & KEY_DOWN) { dy = spd; if (!charging) heroDir = 0; }
                if (pad & KEY_LEFT) { dx = -spd; if (!charging) heroDir = 2; }
                else if (pad & KEY_RIGHT) { dx = spd; if (!charging) heroDir = 3; }
            }

            if (dx || dy)
            {
                step++;
                b = 0;
        PROF(24);
                if (dx && !blocked(px + dx, py)) { px += dx; b = 1; }
                else if (dx) tryUnlock(px + dx * 8, py);
                if (dy && !blocked(px, py + dy)) { py += dy; b = 1; }
                else if (dy) tryUnlock(px, py + dy * 8);
                /* leaning on a block in one direction pushes it (web tryPush) */
        PROF(25);
                if (!b && (dx == 0 || dy == 0)) tryPush();
                else notPushing();
        PROF(26);
                checkExits();
        PROF(27);
                checkCells();
        PROF(28);
            }
            else if (!charging)
                step = 0;
        PROF(6);
            updateCamera();
        }
        pumpRows();       /* stage 23 */
        streamUpdate();   /* (with a window open too: an opened chest shows behind it) */
        pumpTick();

        PROF(7);
        drawHero();
        PROF(8);
        drawNpcs();
        PROF(9);
        lifeDraw();
        PROF(10);
        chalDraw();
        PROF(11);
        combatDraw();
        PROF(12);
        dungeonDraw();
        PROF(13);
        drawBalls();
        drawBike();
        PROF(14);
        hudDraw();
        PROF(15);
        lightFrame();
        PROF(16);
        weatherFrame();
        PROF(17);
        fxTick();
        PROF(18);
        homeTick();
        PROF(19);
        tipTick(pad, pressed);
        tipShow();
        PROF(20);
        rushTick();
        awardTick();
        PROF(21);
        toastVB();
        PROF(22);
        WaitForVBlank();
        PROF(23);
        flushTextVB();
    }
    return 0;
}
