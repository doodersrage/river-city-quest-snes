/* River City Quest (SNES), stage 15d: the calendar and everything that runs on it, awards, New Game+ and the
   boss rush (web extras.js seasons and events, life.js First Friday, rva.js festivals, systems.js ACH and RUSH).
   A SNES has no clock, so the year is the game's own: every in-game day moves it on, a month is three days
   (a year about six hours of play), and a new game starts on April 1st. */
#include <snes.h>
#include "game.h"

u8 cardCount(void);
u8 photoCount(void);
u8 pinCount(void);
u8 medalCount(void);
u8 nightLevel(void);
void dropPickup(s16 x, s16 y, u8 kind, u8 id);
void enterMap(u8 i);
void loadGame(u8 slot);
void resetProgress(void);
extern u8 fishN[], loreRead[], cardReturn;
extern u8 saveSlot;
extern u16 playMin;
extern s16 npcX[];
extern u8 retMap;

u16 dayNum;                            /* days since the game's first, April 1st is day 9 */
u8 festRockY, festFolkY, tomatoY;      /* the year (+1) each was last given out */
u8 galleryAsk, paintGot, nightKills, cookedBits, ngLevel;
u8 awardGot[4];

static const char *const monName[12] = {"JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"};
static const char *const dayName[7] = {"MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"};

u8 month(void) { return (dayNum / 3) % 12; }
u8 weekday(void) { return dayNum % 7; }
u8 yearNum(void) { return dayNum / 36 + 1; }
u8 season(void) /* 0 winter, 1 spring, 2 summer, 3 fall (web season()) */
{
    u8 m = month();
    return m == 11 || m < 2 ? 0 : m < 5 ? 1 : m < 8 ? 2 : 3;
}
u8 firstFriday(void) { return weekday() == 4 && nightLevel() >= 2; }

/* "FRI MAY 2" into d (10 bytes) */
void dateText(char *d)
{
    const char *a = uiText(dayName[weekday()]), *b = uiText(monName[month()]);
    u8 n = dayNum % 3 + 1;
    d[0] = a[0], d[1] = a[1], d[2] = a[2], d[3] = ' ';
    d[4] = b[0], d[5] = b[1], d[6] = b[2], d[7] = ' ';
    d[8] = '0' + n, d[9] = 0;
}

/* ---------- a banner across the bottom of the screen that doesn't stop the game (web toast) ----------
   It's written into the window's own buffer on a row of its own while no window is open, and goes to VRAM the way
   the window does. */
extern u16 boxMap[];
extern u8 boxDirty;
static char toastMsg[33];
u16 toastT;
static u8 toastShown;
/* stage 21: banners wait their turn. A new one used to change the text without drawing it again, so one that came
   while another was up never showed. */
#define TOAST_Q 3
static char toastQ[TOAST_Q][33];
u8 toastQN;
static void toastCopy(char *d, const char *s)
{
    u8 i = 0;
    while (s[i])
    {
        if (i >= 32) break;
        d[i] = s[i];
        i++;
    }
    d[i] = 0;
}
#define TOAST_LINE 5 /* row 25 with the window's rows at 20 */
static void toastRow(u8 on)
{
    u8 c, n = 0;
    const char *s = toastMsg;
    for (c = 0; c < 32; c++) boxMap[TOAST_LINE * 32 + c] = 0;
    if (on)
    {
        while (s[n]) n++;
        c = n < 32 ? (32 - n) >> 1 : 0;
        while (*s && c < 32) boxMap[TOAST_LINE * 32 + c++] = (FONT_GOLD + (u8)*s++ - 32) | 0x2000;
    }
    boxDirty = 1;
    toastShown = on;
}
void toast(const char *s)
{
    s = uiText(s);
    if (toastT)
    {
        if (toastQN < TOAST_Q)
        {
            toastCopy(toastQ[toastQN], s);
            toastQN++;
        }
        return;
    }
    toastCopy(toastMsg, s);
    toastT = 180;
    toastShown = 0;
}
/* at once (it answers a button); the one it interrupts comes back after, if there's room */
void toastNow(const char *s)
{
    if (toastT)
        if (toastQN < TOAST_Q)
        {
            toastCopy(toastQ[toastQN], toastMsg);
            toastQN++;
        }
    toastCopy(toastMsg, uiText(s));
    toastT = 180;
    toastShown = 0;
}
static void toastNext(void)
{
    u8 i;
    if (!toastQN)
    {
        toastRow(0);
        return;
    }
    toastCopy(toastMsg, toastQ[0]);
    toastQN--;
    for (i = 0; i < toastQN; i++) toastCopy(toastQ[i], toastQ[i + 1]);
    toastT = 180;
    toastShown = 0;
}
/* game loop, once a frame */
void toastVB(void)
{
    if (!toastT) return;
    if (boxState) /* a window's open: it has the rows; the banner waits */
    {
        toastShown = 0;
        return;
    }
    if (boxTop != 20)
    { /* the last window's rows at the top have to be cleared first, or they'd stay on screen */
        if (boxDirty) return;
        boxTop = 20;
    }
    if (!toastShown) toastRow(1);
    if (--toastT == 0) toastNext();
}
void toastVBlank(void) {}
u8 inLoop;

/* ---------- awards (web ACH) ---------- */
static u8 loreAll(void)
{
    u8 k;
    for (k = 0; k < LORE_COUNT; k++)
        if (!((loreRead[k >> 3] >> (k & 7)) & 1)) return 0;
    return 1;
}
static u8 fishAll(void)
{
    u8 k;
    for (k = 0; k < FISH_COUNT; k++)
        if (!fishN[k]) return 0;
    return 1;
}
static u8 awardMet(u8 k)
{
    switch (k)
    {
    case 0: return hasLantern;
    case 1: return keystones == 15;
    case 2: return gameWon;
    case 3: return (roomFlags[MAP_TREDEGAR_BOSS] & ROOM_BOSS) != 0;
    case 4: return (roomFlags[MAP_CONSERV_BOSS] & ROOM_BOSS) != 0;
    case 5: return pinCount() >= CHAL_COUNT;
    case 6: return loreAll();
    case 7: return cardCount() >= CARD_COUNT;
    case 8: return fishAll();
    case 9: return bateauDone;
    case 10: return frogsDone;
    case 11: return pieces >= 8;
    case 12: return nightKills >= 25;
    case 13: return coins >= 999;
    case 14: return gameWon && playMin < 60;
    case 15: return gameWon && ngLevel;
    case 16: return secretCount() >= SECRET_COUNT;
    case 17: return medals & 1;
    case 18: return miniBest[MINI_PIN] >= 8000;
    case 19: return miniBest[MINI_DERBY] && miniBest[MINI_DERBY] < raceGold[0];
    case 20: return dogName != 0;
    case 21: return photoCount() >= PHOTO_COUNT;
    case 22: return cookedBits == 7;
    case 23: return miniBest[MINI_TRAIL] && miniBest[MINI_TRAIL] < raceGold[1];
    case 24: return galleryDone;
    }
    return 0;
}
u8 awardHas(u8 k) { return (awardGot[k >> 3] >> (k & 7)) & 1; }
u8 awardCount(void)
{
    u8 k, n = 0;
    for (k = 0; k < AWARD_COUNT; k++) n += awardHas(k);
    return n;
}
static char awTxt[34];
static u8 awK;
/* game loop: one award looked at a frame; a new one gets a jingle and the banner */
void awardTick(void)
{
    const char *s;
    u8 i;
    if (rushOn) return;
    if (frameCount & 7) return;   /* one look every 8 frames */
    awK = awK + 1 >= AWARD_COUNT ? 0 : awK + 1;
    /* (one test a line: as one with ||, 816-tcc's code gave every award you have again each time round) */
    if (awardHas(awK)) return;
    if (!awardMet(awK)) return;
    awardGot[awK >> 3] |= 1 << (awK & 7);
    sfx(SFX_JING);
    s = uiText("AWARD: ");
    for (i = 0; *s; i++) awTxt[i] = *s++;
    s = uiText(awardName[awK]);
    while (*s && i < 31) awTxt[i++] = *s++;
    awTxt[i++] = '!';
    awTxt[i] = 0;
    toast(awTxt);
}

/* the START menu's award list */
#define BOX_AWARDS 12
extern u8 qCur, qTop;
void drawAwards(void)
{
    u8 r, j;
    boxDrawFrame();
    boxText(1, 2, (u8 *)"AWARDS", FONT_GOLD);
    boxNum(1, 29, AWARD_COUNT);
    boxPut(1, 27, FONT_GOLD + '/' - 32);
    boxNum(1, 26, awardCount());
    for (r = 0; r < 4; r++)
    {
        j = qTop + r;
        if (j >= AWARD_COUNT) break;
        boxPut(2 + r, 2, j == qCur ? FONT_GOLD + '>' - 32 : FILL);
        boxText(2 + r, 3, (u8 *)awardName[j], awardHas(j) ? FONT_GOLD : FONT_WHITE);
    }
    boxText(6, 2, (u8 *)"A: READ   B: BACK", FONT_GOLD);
    boxState = BOX_AWARDS;
}
void openAwards(void)
{
    qCur = 0;
    qTop = 0;
    drawAwards();
}
void updateAwards(u16 pressed)
{
    if (pressed & KEY_A)
    {
        cardReturn = 5;
        openTextAt((u8 *)&jour_txt + awTxtOfs[qCur]);
    }
    else if (pressed & (KEY_B | KEY_START))
        closeText();
    else if ((pressed & KEY_UP) && qCur > 0)
    {
        qCur--;
        if (qCur < qTop) qTop = qCur;
        sfx(SFX_MENU);
        drawAwards();
    }
    else if ((pressed & KEY_DOWN) && qCur + 1 < AWARD_COUNT)
    {
        qCur++;
        if (qCur >= qTop + 4) qTop = qCur - 3;
        sfx(SFX_MENU);
        drawAwards();
    }
}

/* ---------- the calendar's people: the festival host, the tomato farmer, the curator (NPC byte 8, 23-25) ---------- */
u8 calendarTalk(u8 *rec)
{
    u8 t = rec[9], y = yearNum();
    if (rec[8] == TALK_FEST)
    {
        if (month() == 9 || month() == 4)
        {
            u8 folk = month() == 9;
            if ((folk ? festFolkY : festRockY) != y)
            {
                if (folk) festFolkY = y;
                else festRockY = y;
                coins = coins + 30 > 999 ? 999 : coins + 30;
                sfx(SFX_JING);
                openText(t + (folk ? 0 : 1));
            }
            else openText(t + (folk ? 2 : 3));
            return 1;
        }
        return 0; /* quiet today: come back in May or October */
    }
    if (rec[8] == TALK_TOMATO)
    {
        if (month() != 6) return 0;
        if (tomatoY != y)
        {
            tomatoY = y;
            ingr[3] += 3;
            sfx(SFX_JING);
            openText(t);
        }
        else openText(t + 1);
        return 1;
    }
    if (rec[8] == TALK_CURATOR)
    {
        if (galleryDone) openText(t + 2);
        else if (paintGot == 7)
        {
            galleryDone = 1;
            coins = coins + 50 > 999 ? 999 : coins + 50;
            sfx(SFX_JING);
            openText(t + 1);
        }
        else if (!galleryAsk)
        {
            galleryAsk = 1;
            paintSpawn();
            openText(t);
        }
        else openText(t + 3);
        return 1;
    }
    return 0;
}

/* the paintings on this map, while the curator's looking for them (First Friday nights) */
void paintSpawn(void)
{
    u8 k;
    if (!galleryAsk) return;
    if (galleryDone) return;
    if (!firstFriday()) return;
    for (k = 0; k < 3; k++)
        if (!(paintGot & (1 << k)) && curMap == (k < 2 ? MAP_BROAD : MAP_JWARD))
            dropPickup(paintSpot[k * 2] * 16 + 8, paintSpot[k * 2 + 1] * 16 + 8, PK_PAINT, k);
}
void gotPainting(u8 k)
{
    paintGot |= 1 << k;
    sfx(SFX_SECRET);
    openTextAt((u8 *)&jour_txt + TXJ_PAINT);
}

/* each map: the curator only stands on Broad Street on First Friday nights; seasonal banners */
void calendarLoad(void)
{
    u8 k;
    u8 *rec;
    for (k = 0; k < npcCount; k++)
    {
        rec = wld + WLD_NPCS + k * NPC_REC;
        if (rec[8] == TALK_CURATOR && !firstFriday()) npcX[k] = -400; /* off the map */
    }
    paintSpawn();
    if (rushOn) return;
    if (firstFriday() && (curMap == MAP_BROAD || curMap == MAP_JWARD)) toast("FIRST FRIDAY! GALLERIES OPEN LATE.");
    else if (curMap == MAP_CANAL && (month() == 9 || month() == 4)) toast(month() == 9 ? "THE FOLK FESTIVAL IS ON!" : "IT'S DOMINION RIVERROCK!");
    else if (curMap == MAP_FAN && (month() == 2 || month() == 3)) toast("MONUMENT AVENUE 10K SEASON!");
    else if ((curMap == MAP_FAN || curMap == MAP_CARYTOWN) && month() == 11) toast("HOLIDAY LIGHTS ARE UP!");
    else if (owIdx[curMap] != 255 && month() == 6 && curMap == MAP_SHOCKOE) toast("HANOVER TOMATOES ARE IN!");
}

/* the clock passed midnight */
void newDay(void)
{
    dayNum++;
}

/* ---------- the boss rush (web RUSH): every boss in a row, with all your gear, against the clock ---------- */
u8 rushOn, rushI, rushSlot, rushPend;
u16 rushSec;
static u8 rushSub, rushFix;
static const u8 rushMap[7] = {BOSS_MAPS};
static char rushTxt[120];

static void rushGo(void)
{
    px = 128;
    py = 8 * 16 + 8;
    heroDir = 1;
    hp = hpMax;
    inv = 60;
    retMap = 255;
    dentMap = 255;
    enterMap(rushMap[rushI]);
    rushFix = 1;
}

/* from the title: slot's progress, then the gear */
void slotKeep(void);
void slotPutBack(u8 slot);
void rushStart(u8 slot)
{
    u8 k;
    loadGame(slot);
    slotKeep(); /* the slot as it is, for the end of the rush */
    rushFix = 1;
    rushSlot = slot;
    saveSlot = 0; /* nothing saves during a rush */
    hasLantern = hasHook = hasPowder = hasBug = hasShield = 1;
    hasBalls = hasShoes = hasBottle = 1;
    bottleFull = 1;
    capBalls = balls = 50;
    capPowder = powder = 16;
    hpMax = hp = 20;
    eqItem = ITEM_HOOK;
    eqItemY = 0;
    for (k = 0; k < 7; k++) roomFlags[rushMap[k]] = ROOM_SEEN; /* every boss there again, no speeches */
    rushOn = 1;
    rushI = 0;
    rushSec = 0;
    rushSub = 0;
    rushPend = 0;
    curMap = rushMap[0];
    px = 128;
    py = 8 * 16 + 8;
    heroDir = 1;
}

static char *putS(char *d, const char *s)
{
    s = uiText(s);
    while (*s) *d++ = *s++;
    return d;
}
static char *putT(char *d, u16 sec)
{
    u16 m = sec / 60, s = sec % 60;
    if (m >= 10) *d++ = '0' + m / 10;
    *d++ = '0' + m % 10;
    *d++ = ':';
    *d++ = '0' + s / 10;
    *d++ = '0' + s % 10;
    return d;
}

/* the run's over, won or lost: the result, then back to the slot's own game when it's read */
static void rushOver(u8 won)
{
    char *d = rushTxt;
    u16 best;
    rushPend = 2;
    d = putS(d, "Boss Rush") + 1;
    if (won)
    {
        consoleLoadSramWithOffset((u8 *)&best, 2, 3 * 1024);
        if (best == 0 || best == 0xFFFF || rushSec < best)
        {
            best = rushSec;
            consoleCopySramWithOffset((u8 *)&best, 2, 3 * 1024);
        }
        d = putS(d, "All seven, in ");
        d = putT(d, rushSec);
        d = putS(d, "!\nYour best: ");
        d = putT(d, best);
        d = putS(d, ".");
    }
    else
    {
        d = putS(d, "The fog takes you.\nBoss rush over: you beat ");
        *d++ = '0' + rushI;
        d = putS(d, " of 7.");
    }
    *d = 0;
    sfx(won ? SFX_FANFARE : SFX_FAIL);
    openTextAt((u8 *)rushTxt);
}

/* a boss is down */
void rushBoss(void)
{
    if (++rushI >= 7) rushOver(1);
    else rushPend = 1; /* the next one once its last words are read */
}

/* the hero fell */
void rushDied(void)
{
    dying = 0;
    rushOver(0);
}

/* game loop, with nothing on screen */
void rushTick(void)
{
    if (!rushOn) return;
    if (!bossIn) rushSub++; /* (only the clock waits while a boss comes in: the slot's still put back below) */
    if (rushSub >= 60)
    {
        rushSub = 0;
        if (rushSec < 65535) rushSec++;
    }
    if (boxState) return;
    if (rushFix)
    { /* the slot written back as it was after each boss room's start (see slotKeep) */
        rushFix = 0;
        slotPutBack(rushSlot);
    }
    if (rushPend == 1)
    {
        rushPend = 0;
        rushGo();
    }
    else if (rushPend == 2)
    { /* back to the slot as it was saved */
        rushOn = 0;
        rushPend = 0;
        slotPutBack(rushSlot);
        loadGame(rushSlot);
        enterMap(curMap);
    }
}

/* ---------- New Game+ (web newGamePlus): keep the cards, the fish, the awards; foes hit harder ---------- */
void newGamePlus(u8 slot)
{
    u16 c;
    u8 f[FISH_COUNT], a[4], k, ng;
    loadGame(slot);
    c = cards;
    for (k = 0; k < FISH_COUNT; k++) f[k] = fishN[k];
    for (k = 0; k < 4; k++) a[k] = awardGot[k];
    ng = ngLevel + 1;
    resetProgress();
    cards = c;
    for (k = 0; k < FISH_COUNT; k++) fishN[k] = f[k];
    for (k = 0; k < 4; k++) awardGot[k] = a[k];
    ngLevel = ng;
    saveSlot = slot;
    toast("NEW GAME+: FOES HIT HARDER.");
}

void calendarReset(void)
{
    u8 k;
    dayNum = 9; /* April 1st */
    festRockY = festFolkY = tomatoY = 0;
    galleryAsk = paintGot = nightKills = cookedBits = ngLevel = 0;
    for (k = 0; k < 4; k++) awardGot[k] = 0;
    rushOn = 0;
    rushPend = 0;
    toastT = 0;
    toastQN = 0;
}
