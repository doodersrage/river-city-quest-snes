/* Shared state between main.c (world, text) and combat.c (fighting). */
#ifndef GAME_H
#define GAME_H
#include <snes.h>
#include "maps.h"
/* VBlank's budget (src/audio.c): the scanline now, and whether a copy of n bytes still ends before VBlank does.
   A real SNES drops VRAM writes after it (black tiles that stay); the emulator we test in lets them through. */
u16 vlineNow(void);
u8 vbFits(u16 bytes);
#ifdef VRAMCHK
void dmaVramChk(u8 *src, u16 dst, u16 size, u16 line, const char *file);
#define dmaCopyVram(s, d, n) dmaVramChk((u8 *)(s), (d), (n), __LINE__, __FILE__)
#endif
#include "../data/audio/sfx.h"

/* audio (audio.c): every frame wait also feeds the sound driver */
void audioInit(void);
void playSong(u8 song);
void songForMap(void);
void sfx(u8 id);
void rcqVBlank(void);

/* day, night and dark rooms (light.c) */
extern u16 dayClock;
extern u8 darkLevel;
void lightInit(void);
void lightFrame(void);
void lightVBlank(void);
u8 isNight(void);

/* weather (weather.c) */
extern u8 wx, wxK;
void weatherInit(void);
void weatherFrame(void);
u8 boltLevel(void);
extern u8 fxLate;
void fxWater(void);
u8 weatherTint(void);
extern u8 curSong;
#ifndef RCQ_AUDIO_C
#define WaitForVBlank() rcqVBlank()
#endif

extern u8 mapW, mapH; /* in 16px cells: 32x22 outdoors, 16x11 in rooms */
#define MAP_PX_W ((s16)mapW * 16)
#define MAP_PX_H ((s16)mapH * 16)
#define SCREEN_W 256
#define SCREEN_H 224
#define HALF 5 /* collision box half-size, as in the web game */
#define ABS(v) ((v) < 0 ? -(v) : (v))

/* OAM slots (lower slots draw on top). pvsneslib ids are slot * 4. */
#define OAM_HEARTS 0  /* 10 */
#define OAM_COIN 10
#define OAM_DIGITS 60 /* 3 (stage 12: moved up, the hero's head takes 13) */
#define OAM_HERO 14
#define OAM_PADDLE 15
#define OAM_PADDLE2 11 /* stage 13c: the paddle's other three quarters */
#define OAM_PADDLE3 12
#define OAM_PADDLE4 63
#define OBJ_PADDLE2 160 /* its art, streamed: tiles 160-163, 176-179, 192-195, 208-211 */
void paddleVBlank(void);
void bossBgLoad(void);
void bossBgVBlank(void);
void boomVBlank(void);
#define OAM_NPCS 16   /* MAX_NPCS */
#define OAM_ENEMIES 20
#define OAM_PICKUPS 26
#define OAM_BOSS 40   /* 9 */
#define OAM_SHOTS 50  /* 10 */
#define OAM_HOOK 64   /* 14 */
#define OAM_BOMBS 80  /* 2 */
#define OAM_BOOM 82   /* 4 */
#define OAM_BICON 86  /* 3: item icon and count */
#define OAM_BUG 89
#define OAM_BLOCK2 100 /* stage 13d: 4 sprites a block, 100-115 */
#define OBJ_BLOCK2 164
#define OAM_YICON 90  /* stage 18: the item on Y */
#define OAM_BALLS 94  /* 3 */
#define OAM_BIKE 97
#define OAM_NPCTOP 36  /* 4: their heads (stage 12) */
#define OAM_HEROTOP 13 /* the hero's head (stage 12: 16x32), just above his body */
#define MAX_EN 6
#define MAX_PK 10 /* room for a challenge's eight tokens */
#define PK_TOKEN 15
#define PK_FLAG 16
#define PK_FROG 17

/* VRAM (word addresses) */
#define VRAM_BG1_CHR 0x0000
#define VRAM_BG1_MAP 0x4000
#define VRAM_BG3_CHR 0x5000
#define VRAM_BG3_MAP 0x5800
#define VRAM_OBJ_CHR 0x6000

/* roomFlags bits */
/* Stage 22: what a save holds. The lists in the middle of a save keep the lengths they had at stage 20 for good
   (SV_*, the released game's): a longer one would move everything after it and break every save. What rooms added
   since need (SVX_*) is at the end of the extension block (src/save.c), at lengths that don't change either. */
#define SV_MAPS 79
#define SVX_MAPS 16
#define SV_AREAS 8
#define SVX_AREAS 2
#define SV_CHESTB 6  /* bytes, a bit each, from here on */
#define SVX_CHESTB 2
#define SV_LINKB 3
#define SVX_LINKB 1
#define SV_PICKB 2
#define SVX_PICKB 1
#define SV_LOREB 9
#define SV_FISH 5
#define SV_PHOTOB 4
#define ROOM_CLEARED 1
#define ROOM_BOSS 2
#define ROOM_CONTAINER 4
#define ROOM_SEEN 8
#define ROOM_SOLVED 16 /* clear rooms when cleared, lamp rooms when every brazier is lit */

extern u8 *colGrid;
extern u8 curMap;
extern s16 px, py, camX, camY;
extern u8 heroDir, step;
extern u16 frameCount;
extern u8 npcCount;
extern s16 npcX[], npcY[];
extern u8 npcDir[];
extern u8 *wld;

/* hero combat state */
extern u8 hp, hpMax, inv, atk, charging, charge, spin, kt;
extern s8 kx, ky;
extern u16 coins;
extern u8 dying;

extern u8 *chests;
extern u8 chestOpen[];
extern u8 roomArea, roomSolve, roomBoss, roomEntry;
extern u8 *dynPtr, *stairsPtr;
extern u8 roomFlags[];
extern u8 keys[];
extern u8 hasHook, hasPowder, hasLantern, hasShield, powder, eqItem, keystones, roomReward, dentMap, hookSt, bossOn;
extern u8 enemiesExisted;
extern u8 enCount, enAlive[];
extern u8 enChal[];
extern u8 pkKind[];
extern s16 pkX[], pkY[];
extern u16 pkLife[];
extern u8 pkHop[];
/* stage 10, part 3: fishing, frogs, landmark cards (fish.c) */
extern u8 hasRod, frogs, frogsDone, cardReturn;
extern u16 cards;
u8 nightLevel(void);
void fishCast(void);
void fishUpdate(u16 pressed);
void frogTick(void);
void gotFrog(void);
void gotPackCard(void);
u8 packSoldOut(void);
u8 cardCount(void);
void openCards(void);
void drawCards(void);
void updateCards(u16 pressed);
void fishReset(void);
extern u8 hasCamera;
void snapPhoto(void);
u8 photoCount(void);
void runAlbum(void);
/* stage 10: neighbourhood challenges and the history quiz (chal.c) */
#define ASK_CHAL 1
#define ASK_QUIZ 2
#define ASK_MINI 3
extern u8 miniOn, lightDirty;
void runMini(u8 k);
void miniVBlank(void);
extern u16 miniBest[];
void chalReset(void);
void miniOffer(u8 k, u8 text);
extern u8 askKind, askN, askCur, chalOn, goldPaddle;
extern const char *askOpt[];
extern u16 pins;
extern u8 loreRead[];
void chalOffer(u8 c);
void askChoose(u8 i);
void chalProgress(void);
void chalKill(u8 k);
u8 chalAt(u8 type, s16 fx, s16 fy);
void chalUpdate(void);
void chalDraw(void);
void chalLoad(void);
void loreMark(u8 text);
u8 pinCount(void);

u8 solidAt(s16 x, s16 y);
extern u8 oamShown[];
u8 sprHideF(u8 slot);
#define sprHide(s) (oamShown[s] && sprHideF(s))
u8 sprAny(u8 first, u8 n);   /* any of these slots shown? (src/sprput.asm) */
void sprPut(u8 slot, u8 large, s16 x, s16 y, u8 prio, u8 flip, u16 tile, u8 pal);
u8 *chestRec(u8 k);
void queuePatch(u8 tx, u8 ty, u8 *w, u8 now);
void hurtHero(s16 sx, s16 sy);
void hurtHeroBy(s16 sx, s16 sy, u8 dmg);
void bombHitsEnemies(s16 x, s16 y);
void useItem(void);
void nextItem(void);
void gotItem(u8 item);
u8 hasItem(u8 item);
void spawnEnemy(u8 type, s16 x, s16 y);
u8 enemyCount(u8 type);
extern u8 *brazPtr, *pickPtr;
extern u8 pickupGot[];
extern u8 carAny;
extern u8 blkN;
extern u8 hasBug, hasCarkey, pieces, hasKayak, tradeItem, melonTaken;
extern u8 parts, bateauDone, hasLure;   /* stage 9: the bateau quest */
/* stage 9: town life (life.c) */
void lifeLoad(void);
void lifeUpdate(void);
void lifeDraw(void);
u8 carHit(s16 x, s16 y);
extern u8 *blkPtr;
u8 blockAtCell(s16 tx, s16 ty);
void tryPush(void);
void notPushing(void);
void gotPiece(void);
void dropPickup(s16 x, s16 y, u8 kind, u8 id);
u8 pickupAt(s16 x, s16 y);
void movePickup(u8 k, s16 x, s16 y);
void collectPickup(u8 k);
u8 bugStunsEnemy(s16 x, s16 y);
void gotKeystone(u8 id);
u8 enBlocked(s16 x, s16 y);
u8 boxSolid(s16 x, s16 y);
u8 riverAt(s16 x, s16 y);
u8 enemiesAlive(void);
u8 hookHitsEnemy(s16 x, s16 y, s16 kx, s16 ky);
void hookGrabsPickup(s16 x, s16 y);
void dungeonInit(void);
void dungeonLoad(void);
void dungeonEntered(void);
void dungeonUpdate(void);
void dungeonDraw(void);
void applyRoomState(u8 now);
u8 tryUnlock(s16 x, s16 y);
u8 bossHit(u8 dmg, u8 src);
void fireHook(void);
u8 blocked(s16 x, s16 y);
void enterMap(u8 i);
void openTextAt(u8 *p);
void openText(u8 i);

void combatInit(void);
void combatLoad(u8 *ene);
void combatUpdate(u16 pad, u16 pressed);
void combatDraw(void);
void hudDraw(void);
u8 heroBusy(void);
void openShop(u8 id);
u16 rnd(void);
void dropKind(s16 x, s16 y, u8 kind);
void cutAt(s16 x, s16 y);

/* the text box (main.c) */
#define BOX_MENU 5
#define FILL (FONT_WHITE)
extern u8 boxState, boxTop;
void boxPut(u8 row, u8 col, u16 tile);
void boxDrawFrame(void);
void boxText(u8 row, u8 col, u8 *s, u16 font);
void boxTextRight(u8 row, u8 right, u8 *s, u16 font);
void boxNum(u8 row, u8 right, u16 v);
void closeText(void);
/* stage 15a (quest.c) */
extern u8 medals;
void drawQuests(void);
void drawJournal(void);
void drawBus(void);
void openQuests(void);
void openJournal(void);
void openBus(void);
/* stage 23: the Pump House (src/pump.c) */
extern u8 waterOn, waterBusy, hdmaWater;
void pumpLoad(void);
u8 pumpInteract(s16 x, s16 y);
void pumpTick(void);
void pumpRows(void);
void pumpVBlank(void);
void waterRegs(void);
void pumpEnter(void);
void toastNow(const char *s);
#define OAM_P2 91         /* stage 21: the 2 over player 2's dog */
void dogStep(void);       /* stage 20: player 2's dog, once a game step (src/home.c) */
extern u8 dogP2;
void rideTo(u8 a, u8 b);  /* stage 19: the Mode 7 ride (src/ride.c) */
void rideVBlank(void);
void rideEnd(void);
extern u8 m7On;
u8 busKey(void);          /* X: the bus map, where the menu has it */
void prevItem(void);
void useItemY(void);
extern u8 eqItemY;        /* the item on Y */
extern u8 hudHp, hudEq, hudEqY; /* what the HUD last showed (255: draw it again) */
extern u8 mosWant;        /* the mosaic register from the next VBlank on */
void updateQuests(u16 pressed);
void updateJournal(u16 pressed);
void updateBus(u16 pressed);
u8 goalStep(void);
/* stage 15b (fx.c) */
#define FX_HURT 0
#define FX_LEAF 1
#define FX_PUFF 2
#define FX_CLANK 3
extern u8 hurtT, partAny;
void burst(s16 x, s16 y, u8 n, u8 kind);
void fxTick(void);
void fxReset(void);
/* stage 15c (home.c) */
#define PK_SECRET 18
#define ASK_DOG 4
#define ASK_EAT 5
#define ASK_COOK 6
#define ASK_BED 7
#define ASK_SALLY 8
extern u8 secretGot[], dogName, foodN[], ingr[], gatorSeen, fireflyDone, tipEnc, galleryDone, warmT8, askTextBase;
extern u16 zoomT;
extern const char *askOpt[];
void drawAsk(void);
void boxDrawFrame(void);
void boxText(u8 row, u8 col, u8 *s, u16 font);
u8 secretCount(void);
u8 hasBasket(void);
void openBasket(void);
u8 homeInteract(s16 fx, s16 fy);
void homeAsk(u8 i);
void homeLoad(void);
void homeTick(void);
void homeReset(void);
void homeVisual(void);
/* stage 15d (calendar.c) */
#define PK_PAINT 19
extern u8 rushOn, ngLevel, nightKills, cookedBits, galleryAsk, paintGot, awardGot[];
extern u16 dayNum;
u8 season(void);
u8 month(void);
u8 firstFriday(void);
void dateText(char *d);
/* stage 15e: Spanish (src/lang.c) */
const char *uiText(const char *s);
u8 *langText(u8 *p);
u8 *shopsBin(void);
void langLoad(void);
void langToggle(void);
void toast(const char *s);
void toastVB(void);
void toastVBlank(void);
extern u8 inLoop;
void awardTick(void);
void drawAwards(void);
void openAwards(void);
void updateAwards(u16 pressed);
u8 awardCount(void);
u8 calendarTalk(u8 *rec);
void calendarLoad(void);
void calendarReset(void);
void paintSpawn(void);
void gotPainting(u8 k);
void newDay(void);
void rushStart(u8 slot);
void rushBoss(void);
void rushDied(void);
void rushTick(void);
void newGamePlus(u8 slot);
void boxPut(u8 row, u8 col, u16 tile);
void boxNum(u8 row, u8 right, u16 v);
void roomVisual(void);
void gotSecret(u8 ow);
void tipTick(u16 pad, u16 pressed);
void tipShow(void);
u8 specialTalk(u8 *rec);
u8 goalOwMap(void);
void checkExits(void);
void checkCells(void);
void settle(void);
extern u16 lastCell;
void hitEnemy(u8 k, u8 dmg, s16 kdx, s16 kdy);
extern s16 enX[], enY[];
extern s16 bossX, bossY, bossZ;
extern u8 bossIn, bossType;
u8 bossPan(void);
extern const s8 dirX[4], dirY[4];

/* gear (gear.c) */
extern u8 hasBalls, hasShoes, hasBike, hasBottle, hasBib;
extern u8 bottleFull, balls, capBalls, capPowder, riding, dash;
extern u8 hudBalls, hudBottle;
void gearInit(void);
void useGear(void);
void gotGear(u8 item);
void updBalls(void);
void drawBalls(void);
void updDash(void);
void drawBike(void);
void hudCount(u8 n);
void openMenu(void);
void updateMenu(u16 pressed);

/* the ending (ending.c) */
#define BOX_ROWS_ALL (8 * 32)
extern u8 gameWon, endingPending;

/* stage 11: saves (save.c) and the title screen (title.c) */
extern u8 saveSlot;
extern char heroName[9];
extern u16 playMin;
void saveInit(void);
void saveGame(void);
void playTick(void);
u8 runTitle(void);
void openIntro(void);
void openNamed(u8 *s);
void dungeonEntered(void);
void rcqNmi(void);
void heroFrame(u8 f);
void heroVBlank(void);
void npcVBlank(void);
void animVBlank(void);
void textVBlank(void);
void gradOff(void);
void animStop(void);
void rcqAnim(u8 *frames, u16 first, u16 count);
/* stage 13: the streamed map (src/stream.c) */
extern u8 sLive;
void streamInit(u8 *ts0, u8 *ts1, u8 *meta, u8 *grid, u8 w, u8 h);
u16 streamPin(u16 first, u16 count);
void streamFull(void);
void streamUpdate(void);
void streamCell(u8 cx, u8 cy, u16 meta);
void streamStop(void);
void streamVBlank(void);
/* the screen shows the map at double size: a map point's place on screen */
#define SX(x) ((s16)(((x) - camX) << 1))
#define SY(y) ((s16)(((y) - camY) << 1))
void drawHero(void);
void sprPair(u8 top, u8 bot, s16 x, s16 y, u16 tile, u8 attr); /* src/sprpair.asm: a 16x32 character */
void runEnding(void);

#endif
