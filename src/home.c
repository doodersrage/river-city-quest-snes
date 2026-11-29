/* River City Quest (SNES), stage 15c: everyday Richmond (web life.js and rva.js).
   A shelter dog that follows you, digs and chases pests; a hidden stash in every neighbourhood; the picnic basket,
   cooking and your row house (bed, mail, trophy shelf, furniture); fireflies on Belle Isle and Texas Beach;
   Old Pompey at the Jefferson; and tips for a new game. */
#include <snes.h>
#include "game.h"

void boxFillLines(void);
extern u8 shopOwned[2][MAX_SHOP_ITEMS];
extern u8 cardReturn;
extern u8 *colGrid;
void queuePatch(u8 tx, u8 ty, u8 *w, u8 now);
void dropPickup(s16 x, s16 y, u8 kind, u8 id);
void hitEnemy(u8 k, u8 dmg, s16 kdx, s16 kdy);
extern u8 enStun[];
u8 medalCount(void);
extern u8 enType[];
#define HOUR 1500 /* light.c: a day is 36000 frames, 0 is 6am */

u8 secretGot[4], dogName, foodN[5], ingr[4], gatorSeen, fireflyDone, tipEnc, galleryDone, askTextBase;
u8 warmT8; /* the stew's warmth, in 8-frame steps (web warm 1800 frames) */
u16 zoomT; /* the cupcake's spring (web zoom 600 frames) */

/* ---------- hidden stashes (web SECRETS): one per neighbourhood, 25 coins ---------- */
u8 secretCount(void)
{
    u8 k, n = 0;
    for (k = 0; k < OW_COUNT; k++)
        if (secretGot[k >> 3] & (1 << (k & 7))) n++;
    return n;
}

static s16 secX, secY; /* this map's stash while it's still there (world px), secX < 0 none */

/* ---------- the dog (web dogTick) ---------- */
#define TRAIL 16
static s16 trX[TRAIL], trY[TRAIL];
static u8 trI;
s16 dogX, dogY; /* world px * 16 */
static u8 dogF, dogCool, dogDig, dogBark, dogLeft, dogMove;
static u16 dogT;
#define OAM_DOG 64 /* the hook's first slot, while it's put away */

void dogReset(void)
{
    u8 k;
    dogX = (px - 10) << 4;
    dogY = (py + 4) << 4;
    for (k = 0; k < TRAIL; k++)
    {
        trX[k] = px;
        trY[k] = py;
    }
    dogDig = 0;
    dogT = 0;
}

/* Stage 20: player 2 is the dog. START on the second pad takes it over, and again lets it go. The main loop calls
   this once a game step, like the hero's own moves (dogTick below runs once a picture), so it keeps its speed on a
   busy street. The dog stays on the screen: the camera is the hero's. */
u8 dogP2;
static u16 p2Last;
static u8 p2Cool, p2Bark, p2Show;
#define P2_SPEED 32 /* 2 px a step (the hero walks 1.5) */

static void p2Bite(void)
{
    u8 k;
    s16 dx, dy;
    if (p2Cool) return;
    p2Cool = 20;
    dogBark = 10;
    sfx(SFX_TALK);
    for (k = 0; k < MAX_EN; k++)
    {
        if (!enAlive[k]) continue;
        dx = (enX[k] >> 4) - (dogX >> 4);
        dy = (enY[k] >> 4) - (dogY >> 4);
        if (ABS(dx) >= 16) continue;
        if (ABS(dy) >= 16) continue;
        hitEnemy(k, 1, dx > 0 ? 32 : -32, dy > 0 ? 32 : -32);
        return;
    }
}

/* the small ones nearby freeze for a second (ghosts don't mind, as with its bite) */
static void p2BarkAt(void)
{
    u8 k;
    if (p2Bark) return;
    p2Bark = 150;
    dogBark = 30;
    sfx(SFX_TALK);
    for (k = 0; k < MAX_EN; k++)
    {
        if (!enAlive[k]) continue;
        if (enType[k] == 6) continue;
        if (ABS((enX[k] >> 4) - (dogX >> 4)) >= 44) continue;
        if (ABS((enY[k] >> 4) - (dogY >> 4)) >= 44) continue;
        enStun[k] = 60;
    }
}

static s16 p2Keep(s16 v, s16 lo, s16 hi)
{
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/* stage 21: the dog may be right behind the hero, so it starts beside them, where there's room */
static const s8 p2Dx[4] = {20, -20, 0, 0};
static const s8 p2Dy[4] = {0, 0, 20, -20};
static void p2Join(void)
{
    u8 k;
    s16 x, y;
    for (k = 0; k < 4; k++)
    {
        x = px + p2Dx[k];
        y = py + p2Dy[k];
        if (boxSolid(x, y)) continue;
        if (x < camX + 8) continue;
        if (x > camX + 120) continue;
        if (y < camY + 16) continue;
        if (y > camY + 108) continue;
        dogX = x << 4;
        dogY = y << 4;
        break;
    }
    p2Show = 180;
    burst(dogX >> 4, (dogY >> 4) - 4, 6, FX_PUFF);
}

void dogStep(void)
{
    u16 pad = padsCurrent(1), pressed = pad & ~p2Last;
    s16 vx = 0, vy = 0, x, y;
    u8 k, in;
    p2Last = pad;
    if (!dogName)
    {
        dogP2 = 0;
        return;
    }
    if (pressed & KEY_START)
    {
        dogP2 = !dogP2;
        dogDig = 0;
        dogMove = 0;
        p2Cool = 0;
        p2Bark = 0;
        sfx(SFX_JING);
        toastNow(dogP2 ? "PLAYER 2 IS THE DOG!" : "THE DOG FOLLOWS YOU AGAIN.");
        if (dogP2) p2Join();
    }
    if (!dogP2) return;
    if (p2Cool) p2Cool--;
    if (p2Bark) p2Bark--;
    if (p2Show) p2Show--;
    if (pad & KEY_LEFT) vx = -P2_SPEED;
    else if (pad & KEY_RIGHT) vx = P2_SPEED;
    if (pad & KEY_UP) vy = -P2_SPEED;
    else if (pad & KEY_DOWN) vy = P2_SPEED;
    dogMove = 0;
    x = dogX >> 4;
    y = dogY >> 4;
    in = boxSolid(x, y);   /* (the camera can drag it into a wall: then it may walk out) */
    if (vx)
    {
        dogMove = 1;
        dogLeft = vx < 0;
        k = in;
        if (!k) k = !boxSolid((dogX + vx) >> 4, y);
        if (k) dogX += vx;
        x = dogX >> 4;
    }
    if (vy)
    {
        dogMove = 1;
        k = in;
        if (!k) k = !boxSolid(x, (dogY + vy) >> 4);
        if (k) dogY += vy;
    }
    dogX = p2Keep(dogX, (camX + 8) << 4, (camX + 120) << 4);
    dogY = p2Keep(dogY, (camY + 16) << 4, (camY + 108) << 4);
    if (pressed & (KEY_A | KEY_B | KEY_Y)) p2Bite();
    if (pressed & (KEY_X | KEY_L | KEY_R)) p2BarkAt();
    /* it fetches coins and hearts */
    x = dogX >> 4;
    y = dogY >> 4;
    for (k = 0; k < MAX_PK; k++)
    {
        if (!pkKind[k]) continue;
        if (pkKind[k] > 2) continue;
        if (ABS(pkX[k] - x) >= 12) continue;
        if (ABS(pkY[k] - y) >= 12) continue;
        collectPickup(k);
    }
}

static void dogTick(void)
{
    s16 tx, ty, dx, dy, d, sp, ex, ey;
    u8 k, foe = 255;
    if (!dogName) return;
    dogT++;
    if (dogP2)
    { /* player 2 has it: only the trail, for when it follows again, and the bark's picture */
        if (dogBark) dogBark--;
        trX[trI] = px;
        trY[trI] = py;
        trI = (trI + 1) & (TRAIL - 1);
        return;
    }
    if (dogCool) dogCool--;
    if (dogBark) dogBark--;
    trX[trI] = px;
    trY[trI] = py;
    trI = (trI + 1) & (TRAIL - 1);
    tx = trX[trI]; /* where you were a moment ago */
    ty = trY[trI];
    sp = 24;
    /* a pest near you and near the dog (not ghosts, not bosses) */
    for (k = 0; k < MAX_EN; k++)
    {
        if (!enAlive[k] || bossOn) continue;
        if (enType[k] == 6) continue;
        ex = enX[k] >> 4;
        ey = enY[k] >> 4;
        if (ABS(ex - (dogX >> 4)) + ABS(ey - (dogY >> 4)) < 70 && ABS(ex - px) + ABS(ey - py) < 110)
        {
            foe = k;
            break;
        }
    }
    if (foe != 255)
    {
        tx = enX[foe] >> 4;
        ty = enY[foe] >> 4;
        sp = 32;
        if (ABS(tx - (dogX >> 4)) < 10 && ABS(ty - (dogY >> 4)) < 10 && !dogCool)
        {
            dogCool = 50;
            dogBark = 20;
            hitEnemy(foe, 1, tx > (dogX >> 4) ? 32 : -32, ty > (dogY >> 4) ? 32 : -32);
            sfx(SFX_TALK);
        }
    }
    else if (secX >= 0 && ABS(secX - px) + ABS(secY - py) < 110)
    { /* it smells the stash */
        tx = secX;
        ty = secY + 6;
        if (ABS(secX - (dogX >> 4)) + ABS(secY - (dogY >> 4)) < 20 && (dogT % 50) == 0)
        {
            dogBark = 20;
            sfx(SFX_TALK);
        }
    }
    else if (dogDig)
    {
        if (!--dogDig)
        { /* a treat: mostly a coin, sometimes a heart */
            dropPickup(dogX >> 4, (dogY >> 4) + 4, (rnd() % 20) < 13 ? 1 : 2, 255);
            burst(dogX >> 4, (dogY >> 4) + 4, 6, FX_LEAF);
        }
        dogMove = 0;
        return;
    }
    else if (mapW == 32 && (dogT % 2400) == 1200 && ABS((dogX >> 4) - px) + ABS((dogY >> 4) - py) < 50 &&
             colGrid[((dogY >> 4) >> 4) * COL_STRIDE + ((dogX >> 4) >> 4)] == CELL_OPEN)
    {
        dogDig = 70;
        return;
    }
    dx = (tx << 4) - dogX;
    dy = (ty << 4) - dogY;
    d = ABS(dx) + ABS(dy);
    dogMove = 0;
    if (d > (foe != 255 || secX >= 0 ? 32 : 256))
    {
        if (d > 60 * 16) sp = sp * 2;
        if (ABS(dx) > sp) dogX += dx > 0 ? sp : -sp; else dogX += dx;
        if (ABS(dy) > sp) dogY += dy > 0 ? sp : -sp; else dogY += dy;
        if (ABS(dx) > 8) dogLeft = dx < 0;
        dogMove = 1;
    }
    if (d > 220 * 16) dogReset(); /* left behind: it catches up */
}

/* a 2 over the dog when player 2 takes it, and over the hero's head while the hero hides it */
static void p2Mark(void)
{
    s16 x = dogX >> 4, y = dogY >> 4;
    u8 hid = 0;
    if (!dogP2)
    {
        sprHide(OAM_P2);
        return;
    }
    if (ABS(x - px) < 10)
        if (ABS(y - py) < 12) hid = 1;
    if (hookSt) hid = 0;
    if (hid) sprPut(OAM_P2, 0, SX(px) - 4, SY(py) - 30, 3, 0, HUD_DIGIT + 2, PAL_HUD);
    else if (p2Show) sprPut(OAM_P2, 0, SX(x) - 4, SY(y) - 24, 3, 0, HUD_DIGIT + 2, PAL_HUD);
    else sprHide(OAM_P2);
}

static void dogDraw(void)
{
    s16 sx, sy;
    u16 t;
    p2Mark();
    if (!dogName || hookSt)
    {
        if (dogName) return;
        return;
    }
    sx = SX(dogX >> 4) - 8;
    sy = SY(dogY >> 4) - 14;
    if (sx < -16 || sx > 256 || sy < -16 || sy > 224)
    {
        sprHide(OAM_DOG);
        return;
    }
    t = dogDig ? OBJ_DOG + 4 : dogMove ? OBJ_DOG + (((dogT >> 3) & 1) << 1) : OBJ_DOG + 6;
    if (dogDig) sy -= (dogT >> 2) & 1;
    sprPut(OAM_DOG, 1, sx, sy, 2, dogLeft, t, PAL_ITEM);
}

/* ---------- fireflies on Belle Isle and Texas Beach on summer-ish nights (web ffTick) ---------- */
#define MAX_FLY 8
#define OAM_FLY 40
static s16 flyX[MAX_FLY], flyY[MAX_FLY];
static u8 flyA[MAX_FLY], flyT[MAX_FLY], flyN;
u8 flyOn;
static const s8 flyDX[8] = {6, 4, 0, -4, -6, -4, 0, 4};
static const s8 flyDY[8] = {0, 4, 6, 4, 0, -4, -6, -4};

static void flyTick(void)
{
    u8 k, any;
    s16 sx, sy;
    any = (curMap == MAP_BELLE || curMap == MAP_TEXAS) && isNight();
    if (!any)
    {
        if (flyOn)
            for (k = 0; k < MAX_FLY; k++) sprHide(OAM_FLY + k);
        flyOn = 0;
        return;
    }
    if (!flyOn)
    {
        for (k = 0; k < MAX_FLY; k++)
        {
            flyX[k] = ((rnd() % 30) * 16 + 24) << 4;
            flyY[k] = ((rnd() % 20) * 16 + 24) << 4;
            flyA[k] = rnd() & 7;
            flyT[k] = rnd();
        }
        flyOn = 1;
        flyN = 0;
    }
    for (k = 0; k < MAX_FLY; k++)
    {
        flyT[k]++;
        if ((flyT[k] & 15) == 0) flyA[k] = (flyA[k] + (rnd() % 3) - 1) & 7;
        flyX[k] += flyDX[flyA[k]];
        flyY[k] += flyDY[flyA[k]];
        if (ABS((flyX[k] >> 4) - px) < 9 && ABS((flyY[k] >> 4) - (py - 6)) < 9)
        { /* caught, and let go somewhere else */
            burst(flyX[k] >> 4, flyY[k] >> 4, 3, FX_CLANK);
            sfx(SFX_COIN);
            flyX[k] = ((rnd() % 30) * 16 + 24) << 4;
            flyY[k] = ((rnd() % 20) * 16 + 24) << 4;
            if (++flyN >= 10 && !fireflyDone)
            {
                fireflyDone = 1;
                sfx(SFX_JING);
                openTextAt((u8 *)&jour_txt + TXJ_FIREFLY);
            }
        }
        sx = SX(flyX[k] >> 4) - 4;
        sy = SY(flyY[k] >> 4) - 4;
        if ((flyT[k] & 32) || sx < -8 || sx > 256 || sy < -8 || sy > 224) sprHide(OAM_FLY + k);
        else sprPut(OAM_FLY + k, 0, sx, sy, 3, 0, OBJ_FLY, PAL_ITEM);
    }
}

/* ---------- Old Pompey in the Jefferson's fountain (web drawGator) ---------- */
static const s8 sinT16[16] = {0, 6, 11, 15, 16, 15, 11, 6, 0, -6, -11, -15, -16, -15, -11, -6};
static void gatorDraw(void)
{
    u8 k, ph;
    s16 x, y, f;
    if (curMap != MAP_JEFFERSON) return;
    ph = (frameCount >> 4) & 15;
    x = 128 + sinT16[ph] * 20 / 16;
    y = 64 + sinT16[(ph * 2 + 3) & 15] * 3 / 16;
    f = sinT16[(ph + 4) & 15] < 0; /* swimming left */
    for (k = 0; k < 3; k++)
        sprPut(40 + k, 1, SX(x) - 24 + (f ? (2 - k) : k) * 16, SY(y) - 10, 2, f, OBJ_GATOR + k * 2, 6);
}

/* ---------- the picnic basket (web eatMenu) ---------- */
static const u8 foodHeal[5] = {2, 6, 99, 2, 8};
static const char *const foodName[5] = {"CUPCAKE", "HAM BISCUIT", "BRUNSWICK STEW", "RAINBOW COOKIE", "BOX LUNCH"};
static u8 askMap[4];

u8 hasBasket(void)
{
    return shopOwned[1][0] != 0;
}

void openBasket(void)
{
    u8 k, n = 0;
    for (k = 0; k < 5 && n < 4; k++)
        if (foodN[k])
        {
            askMap[n] = k;
            askOpt[n++] = foodName[k];
        }
    if (!n)
    {
        openTextAt((u8 *)&jour_txt + TXJ_BASKET0);
        return;
    }
    closeText();
    boxDrawFrame();
    boxText(1, 2, (u8 *)"PICNIC BASKET", FONT_GOLD);
    askKind = ASK_EAT;
    askN = n;
    askCur = 0;
    drawAsk();
}

/* ---------- home (web homeInteract) ---------- */
static const u8 bossMaps[7] = {BOSS_MAPS};
static u8 mailI;

static u8 letterHas(u8 k)
{
    if (k == 0) return gameWon;
    if (k == 1) return (roomFlags[MAP_TREDEGAR_BOSS] & ROOM_BOSS) != 0;
    if (k == 2) return bateauDone;
    if (k == 3) return frogsDone;
    if (k == 4) return miniBest[MINI_DERBY] && miniBest[MINI_DERBY] < raceGold[0];
    return galleryDone;
}

static u8 near(s16 fx, s16 fy, u8 cx, u8 cy)
{
    return ABS(fx - (cx * 16 + 8)) < 20 && ABS(fy - (cy * 16 + 8)) < 20;
}

/* A facing something in the row house: 1 if it was handled */
u8 homeInteract(s16 fx, s16 fy)
{
    u8 k, n;
    if (curMap != MAP_ROWHOUSE) return 0;
    if (near(fx, fy, 13, 8))
    {
        openTextAt((u8 *)&jour_txt + TXJ_BED);
        askKind = ASK_BED;
        askN = 3;
        askCur = 0;
        askOpt[0] = "MORNING";
        askOpt[1] = "EVENING";
        askOpt[2] = "NOT NOW";
        return 1;
    }
    if (near(fx, fy, 10, 1))
    { /* the stove: what you can cook (web RECIPES) */
        if (!hasBasket())
        {
            openTextAt((u8 *)&jour_txt + TXJ_NOBASKET);
            return 1;
        }
        n = 0;
        if (ingr[0] && ingr[1]) askMap[n] = 1, askOpt[n++] = "HAM BISCUIT";
        if (ingr[3] && ingr[0]) askMap[n] = 2, askOpt[n++] = "BRUNSWICK STEW";
        if (ingr[1] && ingr[2]) askMap[n] = 0, askOpt[n++] = "CUPCAKE";
        if (!n)
        {
            openTextAt((u8 *)&jour_txt + TXJ_STOVE);
            return 1;
        }
        boxTop = (SY(py) > 120) ? 0 : 20;
        boxDrawFrame();
        boxText(1, 2, (u8 *)"WHAT SHOULD YOU COOK?", FONT_GOLD);
        askKind = ASK_COOK;
        askN = n;
        askCur = 0;
        drawAsk();
        return 1;
    }
    if (near(fx, fy, 10, 3))
    { /* the table: your mail */
        for (k = 0; k < 6; k++)
        {
            mailI = (mailI + 1) % 6;
            if (letterHas(mailI))
            {
                openTextAt((u8 *)&jour_txt + mailTxt[mailI]);
                return 1;
            }
        }
        openTextAt((u8 *)&jour_txt + TXJ_NOMAIL);
        return 1;
    }
    if (near(fx, fy, 4, 2))
    {
        n = 0;
        for (k = 0; k < 7; k++)
            if (roomFlags[bossMaps[k]] & ROOM_BOSS) n++;
        openTextAt((u8 *)&jour_txt + shelfTxt[n]);
        return 1;
    }
    if (near(fx, fy, 13, 4) && shopOwned[0][4])
    {
        sfx(SFX_JING);
        openTextAt((u8 *)&jour_txt + TXJ_PIANO);
        return 1;
    }
    return 0;
}

/* the answer to one of this file's questions (255: B, not now) */
void homeAsk(u8 i)
{
    u8 k = askKind;
    askKind = 0;
    if (i == 255) return;
    if (k == ASK_DOG)
    {
        dogName = i + 1;
        dogReset();
        sfx(SFX_FANFARE);
        openText(askTextBase + i); /* "BISCUIT is yours! ..." */
        return;
    }
    if (k == ASK_SALLY)
    {
        if (i) return;
        if (coins < 6)
        {
            openText(askTextBase + 2);
            return;
        }
        coins -= 6;
        foodN[4]++;
        sfx(SFX_COIN);
        openText(askTextBase + 1);
        return;
    }
    if (k == ASK_EAT)
    {
        k = askMap[i];
        foodN[k]--;
        hp = hp + foodHeal[k] > hpMax ? hpMax : hp + foodHeal[k];
        if (k == 2) warmT8 = 225;
        if (k == 0) zoomT = 600;
        sfx(SFX_HEART);
        burst(px, py - 8, 8, FX_CLANK);
        openTextAt((u8 *)&jour_txt + eatTxt[k]);
        return;
    }
    if (k == ASK_COOK)
    {
        k = askMap[i];
        if (k == 1) ingr[0]--, ingr[1]--;
        else if (k == 2) ingr[3]--, ingr[0]--;
        else ingr[1]--, ingr[2]--;
        foodN[k == 0 ? 0 : k]++;
        cookedBits |= 1 << k; /* stage 15d: Home Cook */
        sfx(SFX_JING);
        openTextAt((u8 *)&jour_txt + cookTxt[k == 0 ? 2 : k - 1]);
        return;
    }
    if (k == ASK_BED)
    {
        if (i == 2) return;
        if (i == 0 || dayClock >= 14 * HOUR) newDay(); /* sleeping past midnight */
        dayClock = i == 0 ? HOUR : 14 * HOUR; /* 7am or 8pm */
        lightDirty = 1;
        hp = hpMax;
        sfx(SFX_JING);
        openTextAt((u8 *)&jour_txt + TXJ_RESTED);
        return;
    }
}

/* ---------- people with something of their own (the NPC record's byte 8, 20 and up; their texts from byte 9) ---------- */
u8 specialTalk(u8 *rec)
{
    u8 t = rec[9];
    askTextBase = t;
    if (rec[8] == TALK_DOG)
    {
        if (dogName)
        {
            openText(t + 4);
            return 1;
        }
        openText(rec[2]); /* would you like to adopt? */
        askKind = ASK_DOG;
        askN = 4;
        askCur = 0;
        askOpt[0] = "BISCUIT";
        askOpt[1] = "JAMES";
        askOpt[2] = "PEANUT";
        askOpt[3] = "ROSIE";
        return 1;
    }
    if (rec[8] == TALK_SALLY)
    {
        if (!hasBasket()) return 0; /* her usual lines: you'll want a basket */
        openText(t);
        askKind = ASK_SALLY;
        askN = 2;
        askCur = 0;
        askOpt[0] = "A BOX LUNCH";
        askOpt[1] = "NOT NOW";
        return 1;
    }
    if (rec[8] == TALK_GATOR)
    {
        if (!gatorSeen)
        {
            gatorSeen = 1;
            return 0; /* the first time, her usual lines */
        }
        openText(t);
        return 1;
    }
    return calendarTalk(rec); /* the festival host, the tomato farmer, the curator */
}

/* ---------- tips for a new game (web TUT): each shows once its turn comes ---------- */
u16 tipMoved;
u8 tipWait, tipShown;
void tipTick(u16 pad, u16 pressed)
{
    u8 k;
    if (!tipEnc || boxState || miniOn) return;
    k = tipEnc - 1;
    if (pad & (KEY_UP | KEY_DOWN | KEY_LEFT | KEY_RIGHT)) tipMoved++;
    if (tipWait)
    {
        tipWait--;
        return;
    }
    /* each tip's "done": then the next one shows */
    if ((k == 0 && tipMoved > 60) || (k == 1 && hasLantern) || (k == 2 && atk) || (k == 3 && (pressed & KEY_B)) ||
        (k == 4 && (pressed & KEY_START)) || k == 5)
    {
        tipEnc = k + 2 > TIP_COUNT ? 0 : k + 2;
        if (tipEnc && k < 5)
        {
            tipWait = 90;
        }
        return;
    }
}

/* show the tip whose turn it is, once (called when nothing else is on screen) */
void tipShow(void)
{
    if (!tipEnc || boxState || tipWait || tipShown == tipEnc) return;
    tipShown = tipEnc;
    openTextAt((u8 *)&jour_txt + tipTxt[tipEnc - 1]);
}

/* ---------- each map ---------- */
void homeLoad(void)
{
    u8 k;
    u8 ow = owIdx[curMap];
    secX = -1;
    if (ow != 255 && owSecX[ow] != 255 && !(secretGot[ow >> 3] & (1 << (ow & 7))))
    {
        secX = owSecX[ow] * 16 + 8;
        secY = owSecY[ow] * 16 + 8;
        dropPickup(secX, secY, PK_SECRET, ow);
    }
    dogReset();
    flyOn = 0;
    for (k = 0; k < 3; k++) sprHide(40 + k);
}

/* the furniture you've bought, on the row house's fresh grid (from roomVisual) */
void homeVisual(void)
{
    u8 k, *p;
    if (curMap != MAP_ROWHOUSE) return;
    for (k = 0; k < FURN_PATCHES; k++)
    {
        p = (u8 *)furnPatch + k * 11;
        if (shopOwned[0][p[0] + 1]) queuePatch(p[1], p[2], p + 3, 1);
    }
}

/* a stash picked up */
void gotSecret(u8 ow)
{
    secretGot[ow >> 3] |= 1 << (ow & 7);
    secX = -1;
    coins = coins + 25 > 999 ? 999 : coins + 25;
    sfx(SFX_SECRET);
    burst(px, py - 6, 8, FX_CLANK);
    openTextAt((u8 *)&jour_txt + TXJ_SECRET);
}

/* game loop: after the hero's moved */
void homeTick(void)
{
    if (zoomT) zoomT--;
    if (warmT8 && (frameCount & 7) == 0) warmT8--;
    dogTick();
    dogDraw();
    flyTick();
    gatorDraw();
}

void homeReset(void)
{
    u8 k;
    dogP2 = 0;
    p2Show = 0;
    p2Last = 0xFFFF; /* nothing held at the start counts as a press */
    for (k = 0; k < 4; k++) secretGot[k] = 0;
    for (k = 0; k < 5; k++) foodN[k] = 0;
    for (k = 0; k < 4; k++) ingr[k] = 0;
    dogName = 0;
    gatorSeen = 0;
    fireflyDone = 0;
    tipEnc = 1;
    tipShown = 0;
    tipMoved = 0;
    tipWait = 0;
    warmT8 = 0;
    zoomT = 0;
    galleryDone = 0;
}
