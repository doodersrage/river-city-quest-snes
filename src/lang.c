/* River City Quest (SNES), stage 15e: Spanish (web i18n.js). The converter writes a Spanish twin of every text
   bank (sys_es, jour_es, each map's wle, shops_es) and src/lang_es.h: where each text starts in both languages, and
   the ROM's own strings in pairs. SELECT on the title switches; the choice is kept in SRAM. */
#include <snes.h>
#include "game.h"
#include "lang_es.h"

u8 lang;

#define LANG_SRAM (3 * 1024 + 2)

static u8 bankOf(u8 *p) { return ((u8 *)&p)[2]; }
static u16 lowOf(u8 *p) { return *((u16 *)&p); }

/* a text entry's twin: an offset found in en[] gives the same entry in es[] */
static u8 *twin(u8 *p, u8 *base, u16 len, const u16 *en, const u16 *es, u16 n, u8 *esBase)
{
    u16 o, lo, hi, mid;
    if (bankOf(p) != bankOf(base)) return p;
    o = lowOf(p) - lowOf(base);
    /* (one test per line: 816-tcc gets "||" and "&&" wrong here) */
    if (lowOf(p) < lowOf(base)) return p;
    if (o >= len) return p;
    lo = 0; hi = n;
    while (lo < hi)
    {
        mid = (lo + hi) >> 1;
        if (en[mid] == o) return esBase + es[mid];
        if (en[mid] < o) lo = mid + 1; else hi = mid;
    }
    return p;
}

u8 *langText(u8 *p)
{
    if (!lang) return p;
    p = twin(p, (u8 *)&sys_txt, SYS_LEN, sysEn, sysEs, SYS_TEXTS, (u8 *)&sys_es_txt);
    return twin(p, (u8 *)&jour_txt, JOUR_LEN, jourEn, jourEs, JOUR_TEXTS, (u8 *)&jour_es_txt);
}

static s16 cmp(const char *a, const char *b)
{
    while (*a)
    {
        if (*a != *b) break;
        a++;
        b++;
    }
    return (s16)(u8)*a - (s16)(u8)*b;
}

const char *uiText(const char *s)
{
    u16 lo, hi, mid;
    s16 c;
    if (!lang) return s;
    if (!s) return s;
    lo = 0; hi = UI_N;
    while (lo < hi)
    {
        mid = (lo + hi) >> 1;
        c = cmp(s, uiEn[mid]);
        if (!c) return uiEs[mid];
        if (c > 0) lo = mid + 1; else hi = mid;
    }
    return s;
}

u8 *shopsBin(void) { return lang ? (u8 *)&shops_es_bin : (u8 *)&shops_bin; }

static u8 langByte;

void langLoad(void)
{
    consoleLoadSramWithOffset(&langByte, 1, LANG_SRAM);
    lang = langByte == 0xE5;
}

void langToggle(void)
{
    lang ^= 1;
    langByte = lang ? 0xE5 : 0;
    consoleCopySramWithOffset(&langByte, 1, LANG_SRAM);
}
