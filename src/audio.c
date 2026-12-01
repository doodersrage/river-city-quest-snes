/* Music and sound effects through SNESMOD (stage 7). The modules are generated from the web
   game's own songs by tools/mkaudio.py; module 0 holds the sound effects. */
#define RCQ_AUDIO_C
#include "game.h"
#include "../data/audio/soundbank.h"
#include "../data/audio/areasongs.h"

/* Over 32 KB, smconv splits the bank (banks 52 and 53) and names the halves __0 and __1;
   SNESMOD wants them from the last one down. */
extern char SOUNDBANK__0, SOUNDBANK__1;

u8 curSong;

void audioInit(void)
{
    spcBoot();
    spcSetBank(&SOUNDBANK__1);
    spcSetBank(&SOUNDBANK__0);
    curSong = 0;
}

/* change song (blocks while the module uploads: do it with the screen off where we can) */
void playSong(u8 song)
{
    u8 i;
    if (song == curSong) return;
    curSong = song;
    spcStop();
    spcLoad(song);
    for (i = 0; i < SFX_COUNT; i++) spcLoadEffect(i);
    spcPlay(0);
}

/* the song this place plays: the boss theme while a boss is up */
void songForMap(void)
{
    /* web wantSong(): outdoors after dark it's the night theme */
    u8 s = mapSong[curMap], ow = owIdx[curMap];
    if (ow != 255)
        if (areaSong[ow]) s = areaSong[ow]; /* stage 24: a few neighbourhoods have music of their own */
    playSong(bossOn ? SONG_BOSS : mapDark[curMap] == 0 && isNight() ? SONG_NIGHT : s);
}

void sfx(u8 id)
{
    if (curSong) spcEffect(sfxPitch[id], id, (sfxVol[id] << 4) | 8);
}

/* the scanline the beam is on (0-261; VBlank is 225 on) */
u16 vlineNow(void)
{
    u8 lo, hi;
    lo = *(vuint8 *)0x213F;    /* (resets the counter's read flip-flop) */
    lo = *(vuint8 *)0x2137;    /* latch */
    lo = *(vuint8 *)0x213D;
    hi = *(vuint8 *)0x213D & 1;
    return lo | ((u16)hi << 8);
}

/* does a copy of n bytes (plus the call's own time) still finish inside this VBlank? DMA moves about 170 bytes a
   scanline; counted as 128, with four lines to spare for the call itself. In forced blank, always. */
extern u8 mirrorINIDISP;
u8 vbFits(u16 bytes)
{
    u16 l;
    if (mirrorINIDISP & 0x80) return 1;
    l = vlineNow();
    if (l < 225) return 0;
    return l + (bytes >> 7) + 4 <= 261;
}

#ifdef VRAMCHK
#undef dmaCopyVram
u16 vbBad, vbBadLine, lagN, lagMax, loopN;
const char *vbBadFile;
void vramChkHere(u16 line, const char *file)
{
    if (mirrorINIDISP & 0x80) return;
    if (REG_HVBJOY & 0x80) return;
    vbBad++;
    vbBadLine = line;
    vbBadFile = file;
}
void dmaVramChk(u8 *src, u16 dst, u16 size, u16 line, const char *file)
{
    dmaCopyVram(src, dst, size);
    vramChkHere(line, file); /* (after: it's the copy's end that must be inside VBlank) */
}
#endif

void streamVBlankBudget(void);
u8 mosWant;          /* stage 18: the mosaic (size in the high nibble, layers in the low), set at VBlank's start */
static u8 mosShown;
void rcqVBlank(void)
{
    WaitForVBlank();
    if (m7On) rideVBlank();
    if (mosWant != mosShown)
    {
        mosShown = mosWant;
        *(vuint8 *)0x2106 = mosWant;
    }
    textVBlank();  /* the window's gradient on or off: before the copies, or it's too late (stage 22c) */
    if (sLive) streamVBlankBudget(); /* the map's new edge and its scroll first (as much as fits) */
    pumpVBlank(); /* stage 23: the water, with that scroll */
    heroVBlank();
    paddleVBlank();
    bossBgVBlank();
    boomVBlank();  /* a new frame of the hero, if he changed */
    npcVBlank();   /* and of one townsperson */
    animVBlank();  /* and some of the animated tiles */
    lightVBlank();
    if (miniOn) miniVBlank(); /* its score line, while still in VBlank */
    spcProcess();
}
