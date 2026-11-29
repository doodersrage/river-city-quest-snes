/* River City Quest (SNES): three save slots in battery-backed SRAM (stage 11). The game saves itself each time
   you arrive somewhere, like the web game's autosave. A slot is a magic word, then everything that makes up
   your progress in one fixed order, then a checksum; anything that doesn't check out reads as an empty slot. */
#include <snes.h>
#include "game.h"

#define SLOT_SIZE 1024
#define MAGIC0 'R'
#define MAGIC1 'Q'   /* the first layout (stage 11) */
#define MAGIC1X 'X'  /* stage 15: the same, then the extension block */
#define EXT_SIZE 128 /* the extension block: fields added from stage 15 on, the rest zero, so it can grow without moving */

/* a list longer than its place in a save doesn't compile */
typedef char svFitMaps[(MAP_COUNT <= SV_MAPS + SVX_MAPS) ? 1 : -1];
typedef char svFitAreas[(AREA_COUNT <= SV_AREAS + SVX_AREAS) ? 1 : -1];
typedef char svFitChests[(CHEST_COUNT <= (SV_CHESTB + SVX_CHESTB) * 8) ? 1 : -1];
typedef char svFitLinks[(LINK_COUNT <= (SV_LINKB + SVX_LINKB) * 8) ? 1 : -1];
typedef char svFitPicks[(PICKUP_COUNT <= (SV_PICKB + SVX_PICKB) * 8) ? 1 : -1];
typedef char svFitLore[((LORE_COUNT + 7) / 8 == SV_LOREB) ? 1 : -1];
typedef char svFitFish[(FISH_COUNT == SV_FISH) ? 1 : -1];
typedef char svFitPhotos[((PHOTO_COUNT + 7) / 8 == SV_PHOTOB) ? 1 : -1];

extern u8 linkOpen[], roomBraz[], photoGot[], fishN[];
extern u8 shopOwned[2][MAX_SHOP_ITEMS];
extern u8 retMap, retX, retY;
extern u8 hasCan;

u8 saveSlot;          /* 1-3, 0 none */
char heroName[9];
u16 playMin, playSub; /* time played: minutes, and frames toward the next */
u8 saveBuf[SLOT_SIZE];
static u16 sp, saveLen, baseLen;
static u8 svExt;
extern u8 medals, secretGot[], dogName, foodN[], ingr[], gatorSeen, fireflyDone, tipEnc, galleryDone;
extern u8 festRockY, festFolkY, tomatoY, galleryAsk, paintGot, nightKills, cookedBits, ngLevel, awardGot[];
extern u16 dayNum;
u16 wonOfs; /* where gameWon sits in a slot (the title shows New Game+ for a won one) */
static u8 svMode; /* 0 load, 1 save, 2 only count */

static void sv(u8 *v, u16 n)
{
    u16 i;
    if (v == &gameWon) wonOfs = sp;
    if (svMode == 1)
        for (i = 0; i < n; i++) saveBuf[sp + i] = v[i];
    else if (svMode == 0)
        for (i = 0; i < n; i++) v[i] = saveBuf[sp + i];
    sp += n;
}

/* everything that is your progress. The first three are read by the title screen at fixed places. */
static void saveWalk(void)
{
    sp = 2;
    sv((u8 *)heroName, 9);   /* 2 */
    sv((u8 *)&playMin, 2);   /* 11 */
    sv(&hpMax, 1);           /* 13 */
    sv((u8 *)&pins, 2);      /* 14 */
    sv(&hp, 1);
    sv(&curMap, 1);
    sv((u8 *)&px, 2);
    sv((u8 *)&py, 2);
    sv(&heroDir, 1);
    sv(&retMap, 1);
    sv(&retX, 1);
    sv(&retY, 1);
    sv(&dentMap, 1);
    sv((u8 *)&coins, 2);
    sv(chestOpen, SV_CHESTB);   /* (the lists' lengths never change: see SV_* in game.h) */
    sv(linkOpen, SV_LINKB);
    sv(pickupGot, SV_PICKB);
    sv(roomFlags, SV_MAPS);
    sv(roomBraz, SV_MAPS);
    sv(keys, SV_AREAS);
    sv((u8 *)shopOwned, 2 * MAX_SHOP_ITEMS);
    sv(&hasHook, 1);
    sv(&hasPowder, 1);
    sv(&hasLantern, 1);
    sv(&hasShield, 1);
    sv(&hasBug, 1);
    sv(&hasCan, 1);
    sv(&powder, 1);
    sv(&eqItem, 1);
    sv(&hasCarkey, 1);
    sv(&pieces, 1);
    sv(&hasKayak, 1);
    sv(&tradeItem, 1);
    sv(&melonTaken, 1);
    sv(&parts, 1);
    sv(&bateauDone, 1);
    sv(&hasLure, 1);
    sv(&keystones, 1);
    sv(&gameWon, 1);
    sv(&hasBalls, 1);
    sv(&hasShoes, 1);
    sv(&hasBike, 1);
    sv(&hasBottle, 1);
    sv(&hasBib, 1);
    sv(&bottleFull, 1);
    sv(&balls, 1);
    sv(&capBalls, 1);
    sv(&capPowder, 1);
    sv(&goldPaddle, 1);
    sv(loreRead, SV_LOREB);
    sv(&hasRod, 1);
    sv(&hasCamera, 1);
    sv(&frogs, 1);
    sv(&frogsDone, 1);
    sv((u8 *)&cards, 2);
    sv(fishN, SV_FISH);
    sv(photoGot, SV_PHOTOB);
    sv((u8 *)miniBest, 16);
    sv((u8 *)&dayClock, 2);
    if (!svExt) return;
    /* stage 15 extension: add new fields at the end only */
    {
        u16 e0 = sp;
        sv(&medals, 1);
        sv(secretGot, 4);  /* stage 15c */
        sv(&dogName, 1);
        sv(foodN, 5);
        sv(ingr, 4);
        sv(&gatorSeen, 1);
        sv(&fireflyDone, 1);
        sv(&tipEnc, 1);
        sv(&galleryDone, 1);
        sv((u8 *)&dayNum, 2); /* stage 15d */
        sv(&festRockY, 1);
        sv(&festFolkY, 1);
        sv(&tomatoY, 1);
        sv(&galleryAsk, 1);
        sv(&paintGot, 1);
        sv(&nightKills, 1);
        sv(&cookedBits, 1);
        sv(&ngLevel, 1);
        sv(awardGot, 4);
        sv(&eqItemY, 1);   /* stage 18 */
        sv(roomFlags + SV_MAPS, SVX_MAPS);   /* stage 22: the rooms added since */
        sv(roomBraz + SV_MAPS, SVX_MAPS);
        sv(keys + SV_AREAS, SVX_AREAS);
        sv(chestOpen + SV_CHESTB, SVX_CHESTB);
        sv(linkOpen + SV_LINKB, SVX_LINKB);
        sv(pickupGot + SV_PICKB, SVX_PICKB);
        sp = e0 + EXT_SIZE;
    }
}

static u16 checksum(u16 n)
{
    u16 i, c = 0x1234;
    for (i = 0; i < n; i++) c = (c << 1) + (c >> 15) + saveBuf[i];
    return c;
}

/* work out the slot length once, at power-on */
void saveInit(void)
{
    svMode = 2;
    svExt = 0;
    saveWalk();
    baseLen = sp;
    svExt = 1;
    saveWalk();
    saveLen = sp;
    saveSlot = 0;
    playMin = playSub = 0;
}

void saveGame(void)
{
    u16 c;
    if (!saveSlot) return;
    svMode = 1;
    svExt = 1;
    for (c = baseLen; c < saveLen; c++) saveBuf[c] = 0;
    saveWalk();
    saveBuf[0] = MAGIC0;
    saveBuf[1] = MAGIC1X;
    c = checksum(saveLen);
    saveBuf[saveLen] = c & 0xFF;
    saveBuf[saveLen + 1] = c >> 8;
    consoleCopySramWithOffset(saveBuf, saveLen + 2, (saveSlot - 1) * SLOT_SIZE);
}

/* read a slot into the buffer: 1 if it holds a good save */
u8 slotOk(u8 slot)
{
    u16 c;
    u16 n;
    consoleLoadSramWithOffset(saveBuf, saveLen + 2, (slot - 1) * SLOT_SIZE);
    if (saveBuf[0] != MAGIC0 || (saveBuf[1] != MAGIC1 && saveBuf[1] != MAGIC1X)) return 0;
    n = saveBuf[1] == MAGIC1X ? saveLen : baseLen; /* a save from before stage 15 has no extension */
    c = checksum(n);
    svExt = saveBuf[1] == MAGIC1X;
    return saveBuf[n] == (c & 0xFF) && saveBuf[n + 1] == (c >> 8);
}

/* start the game from a slot (one the title saw was good) */
void loadGame(u8 slot)
{
    slotOk(slot); /* the buffer may hold another slot by now; sets svExt */
    if (!svExt)
    {
        u16 i;
        for (i = baseLen; i < saveLen; i++) saveBuf[i] = 0; /* an old save: the new fields start empty */
    }
    svExt = 1;
    svMode = 0;
    saveWalk();
    heroName[8] = 0;
    playSub = 0;
    saveSlot = slot;
}

/* stage 15d: the boss rush keeps the slot as it was loaded, and writes it back as each boss room starts and when the
   rush is over (the rush itself never saves). A second guard: the stray SRAM bytes first seen here came from an
   HDMA enable mask built from uninitialised WRAM, fixed in lightInit. */
static u8 slotBack[SLOT_SIZE];
void slotKeep(void)
{
    u16 i;
    for (i = 0; i < saveLen + 2; i++) slotBack[i] = saveBuf[i];
}
void slotPutBack(u8 slot)
{
    u16 i;
    for (i = 0; i < saveLen + 2; i++) saveBuf[i] = slotBack[i];
    consoleCopySramWithOffset(saveBuf, saveLen + 2, (slot - 1) * SLOT_SIZE);
}

/* wipe a slot */
void eraseSlot(u8 slot)
{
    saveBuf[0] = saveBuf[1] = 0;
    consoleCopySramWithOffset(saveBuf, 2, (slot - 1) * SLOT_SIZE);
}

void playTick(void)
{
    if (++playSub >= 3600)
    {
        playSub = 0;
        if (playMin < 59999) playMin++;
    }
}
