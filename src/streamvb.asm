;---------------------------------------------------------------------------------
; Stage 13: the map at double size, streamed (the C half is src/stream.c; this file can't be stream.asm, which is what compiling stream.c makes).
;
; The tables live in bank $7F. Each VBlank, streamVBlank copies the queued tiles (32 bytes each, from the map's tile
; set in ROM) into their VRAM slots, then writes the queued tilemap words, then sets BG1's scroll, so a frame never
; shows a new scroll without its new edge.
;---------------------------------------------------------------------------------

.include "hdr.asm"

.define UPQ 96      ; tiles a VBlank (a column and a row of new tiles at worst: 29 + 33, and a changed cell)
.define WRQ 96      ; tilemap words a VBlank

.BASE $00
.RAMSECTION ".streamram" BANK $7F SLOT 3
sGrid    DSB 64*32*2     ; the metatile of each 32 px cell (patched as chests open, bushes go...)
sSlotOf  DSB 2048*2      ; the VRAM slot holding each of the map's tiles (0: none)
sRef     DSB 1024*2      ; how many loaded cells use each slot ($4000 and up: pinned, the animated tiles)
sFree    DSB 1024*2      ; free slots, a stack
upAddr   DSB UPQ*2       ; tile uploads: source address in its bank,
upBank   DSB UPQ*2       ; the bank (a word each),
upDst    DSB UPQ*2       ; and the VRAM word address
wrVal    DSB WRQ*2       ; tilemap words to write, in runs, a DMA each:
rnAddr   DSB WRQ*2       ; a run's VRAM word address,
rnSrc    DSB WRQ*2       ; where its words are in wrVal,
rnLen    DSB WRQ*2       ; its bytes,
rnDX     DSB WRQ*2       ; and 1 for a row, 0 for a column
rnN      DSB 2
rnHead   DSB 2           ; the first run not sent yet (times 2)
stRnEnd  DSB 2
upN      DSB 2
upHead   DSB 2           ; the first tile not sent yet (times 2)
stUpEnd  DSB 2
wrN      DSB 2
tsAddr   DSB 4           ; the tile set's two 32 KB chunks: address in bank
tsBank   DSB 2           ; and bank
scrX     DSB 2           ; BG1 scroll to set in the next VBlank
scrY     DSB 2
stMetaAddr DSB 2         ; the metatile table: address in its bank
stMetaBank DSB 2         ; and the bank
stTW     DSB 2           ; the map's size in tiles
stTH     DSB 2
stFreeTop DSB 2
stN      DSB 2           ; (streamReset's byte count)
gridRow  DSB 64*2        ; byte offset of each row of cells in sGrid
ringSlot DSB 64*64*2     ; the slot each place in the tilemap ring shows (0: the blank tile), so a drop needs no lookup
sIdOf    DSB 1024*2      ; the tile (times 2) each slot holds
; Slots nobody uses any more keep their tile (it may come back, and then needs no copy). They wait here, oldest
; first, and are only refilled once the never-used slots (sFree) run out. sInOld marks the ones in the queue, so a
; slot is in it once; one used again meanwhile is passed over when its turn comes.
sOld     DSB 1024*2      ; the queue of slots (a ring)
sInOld   DSB 1024*2
stOldHd  DSB 2           ; its first entry (bytes)
stOldN   DSB 2           ; and how many
.ENDS

.RAMSECTION ".streamdp" BANK 0 SLOT 1
stDP     DSB 48          ; stLine's working state, on the direct page while it runs (see D_* below)
.ENDS

.ENUM 0
D_TX     DW
D_TY     DW
D_DX     DW
D_DY     DW
D_N      DW
D_PUT    DW
D_W      DW
D_ID     DW
D_SLOT   DW
D_T      DW
D_T2     DW
D_MA     DW
D_TW     DW
D_TH     DW
D_FT     DW
D_UN     DW
D_WN     DW
D_RI     DW              ; the tile's place in ringSlot (bytes)
D_RUN    DW              ; the run this line's words are going into (times 2), or $FFFF: none yet
.ENDE

.ifdef FASTROM
.BASE $80
.else
.BASE $00
.endif

.SECTION ".stream_text" SUPERFREE

;---------------------------------------------------------------------------------
; void streamReset(u8 *grid, u16 cells, u16 s0)
; A new map: copy its grid into sGrid, forget every cached tile (sSlotOf, sRef) and fill the free stack with
; slots s0-1 .. 1 (slot 0 is the blank tile, s0.. the pinned animated tiles). In C this took a dozen frames.
streamReset:
    php
    phb
    rep #$30
    lda 6,s
    tax                     ; X = the grid's address
    lda 10,s
    asl a
    sta.l stN               ; bytes to copy
    sep #$20
    lda 8,s
    pha
    plb                     ; DB = the grid's bank
    rep #$20
    ldy.w #0
srGrid:
    tya
    cmp.l stN
    bcs srClear
    lda.w $0000,x
    phx
    tyx
    sta.l sGrid,x
    plx
    inx
    inx
    iny
    iny
    bra srGrid
srClear:
    lda.w #0
    ldx.w #0
srSlot:
    sta.l sSlotOf,x
    inx
    inx
    cpx.w #2048*2
    bne srSlot
    ldx.w #0
srRef:
    sta.l sRef,x
    sta.l sInOld,x
    inx
    inx
    cpx.w #1024*2
    bne srRef
    sta.l stOldHd
    sta.l stOldN
    ; the free stack: sFree[i] = s0 - 1 - i
    lda 12,s
    dec a
    sta.l stFreeTop
    ldx.w #0
srFree:
    cmp.w #0
    beq srDone
    sta.l sFree,x
    inx
    inx
    dec a
    bra srFree
srDone:
    plb
    plp
    rtl

;---------------------------------------------------------------------------------
; void streamSetMeta(u8 *meta)  -- where the metatile table is
streamSetMeta:
    php
    rep #$20
    lda 5,s
    sta.l stMetaAddr
    lda 7,s
    and.w #$00FF
    sta.l stMetaBank
    plp
    rtl

;---------------------------------------------------------------------------------
; void stLine(u16 tx, u16 ty, u16 dx, u16 dy, u16 n, u8 put)
; n tiles from (tx, ty), stepping (dx, dy): put = 1 loads each (caches its tile, queues its tilemap word), 0 drops
; it (one use less of its slot; a slot nobody uses goes back on the free stack). Tiles outside the map load as 0.
; Runs with D on stDP (bank 0 RAM) and DB on the metatiles' bank: the hot state is all direct page.
stLine:
    php
    phb
    phd
    rep #$30
    lda.w #stDP
    tcd
    lda 8,s
    sta.b D_TX
    lda 10,s
    sta.b D_TY
    lda 12,s
    sta.b D_DX
    lda 14,s
    sta.b D_DY
    lda 16,s
    sta.b D_N
    lda 18,s
    and.w #$00FF
    sta.b D_PUT
    lda.l stMetaAddr
    sta.b D_MA
    lda.l stTW
    sta.b D_TW
    lda.l stTH
    sta.b D_TH
    lda.l stFreeTop
    sta.b D_FT
    lda.l upN
    sta.b D_UN
    lda.l wrN
    sta.b D_WN
    lda.w #$FFFF
    sta.b D_RUN
    sep #$20
    lda.l stMetaBank
    pha
    plb                     ; DB = the metatiles' bank
    rep #$20
stLoop:
    lda.b D_N
    bne stGo
    jmp stEnd
stGo:
    dec a
    sta.b D_N
    ; the tile's place in the ring: ((ty & 63) << 6 | (tx & 63)) * 2
    lda.b D_TY
    and.w #63
    xba
    lsr a
    lsr a
    sta.b D_RI
    lda.b D_TX
    and.w #63
    ora.b D_RI
    asl a
    sta.b D_RI
    lda.b D_PUT
    bne stPutOne
    ; ---- drop: one use less of the slot shown there ----
    ldx.b D_RI              ; (not tax: A holds D_PUT, 0, here, and every drop read ring place 0)
    lda.l ringSlot,x
    beq stDN
    sta.b D_SLOT
    asl a
    tax
    lda.l sRef,x
    dec a
    sta.l sRef,x
    bne stDN
    lda.l sInOld,x          ; nobody uses the slot: it keeps its tile, and joins the queue to be refilled
    bne stDN
    inc a
    sta.l sInOld,x
    lda.l stOldN
    asl a
    clc
    adc.l stOldHd
    and.w #2047
    tax
    lda.b D_SLOT
    sta.l sOld,x
    lda.l stOldN
    inc a
    sta.l stOldN
stDN:
    jmp stNext
stPutOne:
    lda.b D_TX
    cmp.b D_TW
    bcs stOutFar
    lda.b D_TY
    cmp.b D_TH
    bcc stIn
stOutFar:
    jmp stOut
stIn:
    ; the cell's metatile: sGrid[gridRow[ty >> 2] + (tx >> 2) * 2]
    lsr a
    lsr a
    asl a
    tax
    lda.l gridRow,x
    sta.b D_T
    lda.b D_TX
    lsr a
    lsr a
    asl a
    clc
    adc.b D_T
    tax
    lda.l sGrid,x
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.b D_T               ; metatile * 32
    lda.b D_TY
    and.w #3
    asl a
    asl a
    sta.b D_T2
    lda.b D_TX
    and.w #3
    adc.b D_T2              ; (carry clear: the asl's shifted out zeros)
    asl a
    adc.b D_T
    clc
    adc.b D_MA
    tay
    lda.w $0000,y           ; the map word
    sta.b D_W
    and.w #$07FF
    asl a
    sta.b D_ID              ; (tile * 2)
    tax
    lda.l sSlotOf,x
    bne stHave
    lda.b D_FT
    beq stOldest
    dec a
    sta.b D_FT
    asl a
    tax
    lda.l sFree,x           ; sFree[top]: a slot not used yet
    bra stGotSlot
stOldest:
    lda.l stOldN
    bne +
    jmp stOut               ; (no slot left: draw the blank tile)
+   dec a
    sta.l stOldN
    lda.l stOldHd
    tax
    inc a
    inc a
    and.w #2047
    sta.l stOldHd
    lda.l sOld,x
    sta.b D_SLOT
    asl a
    tax
    lda.w #0
    sta.l sInOld,x
    lda.l sRef,x
    bne stOldest            ; (used again since: not free)
    lda.l sIdOf,x
    tax
    lda.w #0
    sta.l sSlotOf,x         ; its old tile is forgotten only now
    lda.b D_SLOT
stGotSlot:
    ldx.b D_ID
    sta.l sSlotOf,x
    sta.b D_SLOT
    asl a
    tax
    lda.b D_ID
    sta.l sIdOf,x
    jsr stQueueUp
    lda.b D_SLOT
stHave:
    sta.b D_SLOT
    ldx.b D_RI
    sta.l ringSlot,x
    asl a
    tax
    lda.l sRef,x
    inc a
    sta.l sRef,x
    lda.b D_W
    lsr a
    and.w #$1C00
    ora.b D_SLOT
    sta.b D_T
    lda.b D_W
    and.w #$C000
    ora.b D_T
    bra stWrite
stOut:
    lda.b D_PUT
    beq stNext
    ldx.b D_RI
    lda.w #0
    sta.l ringSlot,x
stWrite:
    sta.b D_T
    jsr stQueueWr
stNext:
    lda.b D_TX
    clc
    adc.b D_DX
    sta.b D_TX
    lda.b D_TY
    clc
    adc.b D_DY
    sta.b D_TY
    jmp stLoop
stEnd:
    lda.b D_FT
    sta.l stFreeTop
    lda.b D_UN
    sta.l upN
    lda.b D_WN
    sta.l wrN
    pld
    plb
    plp
    rtl

; queue the upload of tile D_ID into slot D_SLOT
stQueueUp:
    lda.b D_UN
    cmp.w #UPQ
    bcs stQUFull
    asl a
    tax
    lda.b D_ID              ; (tile * 2)
    and.w #$07FE
    asl a
    asl a
    asl a
    asl a
    sta.b D_T2              ; (tile & 1023) * 32
    lda.b D_ID
    and.w #$0800
    beq stQU0
    lda.l tsAddr+2
    clc
    adc.b D_T2
    sta.l upAddr,x
    lda.l tsBank+1
    bra stQUBank
stQU0:
    lda.l tsAddr
    clc
    adc.b D_T2
    sta.l upAddr,x
    lda.l tsBank
stQUBank:
    and.w #$00FF
    sta.l upBank,x
    lda.b D_SLOT
    asl a
    asl a
    asl a
    asl a
    sta.l upDst,x
    inc.b D_UN
stQUFull:
    rts

; queue the tilemap word D_T for tile (D_TX, D_TY): its place in the 64x64 ring at $4000
stQueueWr:
    lda.b D_WN
    cmp.w #WRQ
    bcc +
    rts                     ; (full)
+   ; the next word of this line's run, unless the line has just crossed into the ring's next 32 tiles
    ldx.b D_RUN
    bmi stQWFind            ; (the line's first word)
    lda.b D_DX
    beq stQWCol
    lda.b D_TX
    bra stQWTest
stQWCol:
    lda.b D_TY
stQWTest:
    and.w #31
    beq stQWFind
    lda.l rnLen,x
    inc a
    inc a
    sta.l rnLen,x
    lda.b D_WN
    asl a
    tax
    lda.b D_T
    sta.l wrVal,x
    inc.b D_WN
    rts
stQWFind:
    lda.b D_TY
    and.w #32
    asl a
    sta.b D_T2              ; (ty & 32) << 1, shifted 5 more below with the row
    lda.b D_TY
    and.w #31
    ora.b D_T2
    asl a
    asl a
    asl a
    asl a
    asl a
    sta.b D_T2              ; ((ty & 31) << 5) + ((ty & 32) << 6)
    lda.b D_TX
    and.w #32
    asl a
    asl a
    asl a
    asl a
    asl a
    ora.b D_T2
    sta.b D_T2
    lda.b D_TX
    and.w #31
    ora.b D_T2
    ora.w #$4000
    sta.b D_T2              ; its VRAM address
    ; an edge is loaded a piece at a time: does this piece carry on the last run? (the same direction, and the
    ; address after its last word) Without this each piece was a run of its own, and the runs ran out
    lda.b D_WN
    beq stQWNew
    lda.l rnN
    beq stQWNew
    dec a
    asl a
    tax
    lda.l rnDX,x
    cmp.b D_DX
    bne stQWNew
    lda.b D_DX
    beq stQWCarryCol
    lda.l rnLen,x
    lsr a                   ; (a row: one word on for each word)
    bra stQWCarry
stQWCarryCol:
    lda.l rnLen,x
    asl a
    asl a
    asl a
    asl a                   ; (a column: 32 for each word)
stQWCarry:
    clc
    adc.l rnAddr,x
    cmp.b D_T2
    bne stQWNew
    stx.b D_RUN
    lda.l rnLen,x
    inc a
    inc a
    sta.l rnLen,x
    bra stQWVal
stQWNew:
    lda.l rnN
    asl a
    tax
    stx.b D_RUN
    lda.b D_T2
    sta.l rnAddr,x
    lda.b D_DX
    sta.l rnDX,x
    lda.w #2
    sta.l rnLen,x
    lda.b D_WN
    asl a
    clc
    adc.w #wrVal
    sta.l rnSrc,x
    lda.l rnN
    inc a
    sta.l rnN
stQWVal:
    lda.b D_WN
    asl a
    tax
    lda.b D_T
    sta.l wrVal,x
    inc.b D_WN
    rts

;---------------------------------------------------------------------------------
; void streamSetTs(u8 k, u8 *chunk)  -- where chunk k (0 or 1) of the tile set is
streamSetTs:
    php
    rep #$30
    lda 5,s                 ; k (a byte; the high byte is the pointer's low byte, masked off)
    and.w #$00FF
    asl a
    tax
    lda 6,s                 ; the chunk's address in its bank
    sta.l tsAddr,x
    txa
    lsr a
    tax
    sep #$20
    lda 8,s                 ; its bank
    sta.l tsBank,x
    plp
    rtl

;---------------------------------------------------------------------------------
; void streamVBlank(void)  -- from rcqVBlank, right after WaitForVBlank
.ifndef STROOM_END
.define STROOM_END 258
.endif
streamVBlank:
    ; stage 16: with the screen on, each copy first checks the beam is still in VBlank with room for it
    ; (scanline 225-257); what doesn't fit moves to the front of its queue for the next VBlank. A real PPU drops
    ; VRAM writes after VBlank; a tile slot whose copy was dropped showed as a blue or black square for good.
    php
    phb
    sep #$20
    lda #$00
    pha
    plb                     ; registers in bank 0
    rep #$30
    ; ---- tiles: one 32-byte DMA each, on channel 0 ----
    lda.l upN
    bne +
    brl stTilesDone
+   asl a
    sta.l stUpEnd
    lda.l upHead
    tax
    ldy.w #0                ; (tiles since the beam was looked at)
    sep #$20
    lda #$80
    sta.w $2115             ; VRAM: increment after the high byte
    lda #$01
    sta.w $4300             ; two registers, $2118/$2119
    lda #$18
    sta.w $4301
    rep #$20
stTile:
    dey
    bpl stTileGo
    ldy.w #3                ; (a look at the beam every fourth tile: four take about two lines)
    jsr stRoom
    bcs stTileGo
    txa
    sta.l upHead            ; the rest next VBlank. No words either: they may name tiles still waiting;
    brl stNoScroll          ; nor the scroll, which would show them
stTileGo:
    lda.l upDst,x
    sta.w $2116
    lda.l upAddr,x
    sta.w $4302
    lda.l upBank,x
    sta.w $4304             ; (and the size's low byte, set next)
    lda.w #32
    sta.w $4305
    sep #$20
    lda #$01
    sta.w $420B             ; go
    rep #$20
    inx
    inx
    txa
    cmp.l stUpEnd
    bcc stTile
    lda.w #0
    sta.l upN
    sta.l upHead
stTilesDone:
    ; ---- tilemap words: one DMA a run (rnHead: the first not sent yet) ----
    lda.l rnN
    beq stWordsDone
    asl a
    sta.l stRnEnd
    lda.l rnHead
    tax
    sep #$20
    lda #$01
    sta.w $4300
    lda #$18
    sta.w $4301
    lda #$7F
    sta.w $4304             ; (wrVal's bank)
    rep #$20
stRun:
    jsr stRoom
    bcs +
    txa
    sta.l rnHead            ; the rest next VBlank, and the scroll with it
    brl stNoScroll
+   sep #$20
    lda.l rnDX,x
    eor #$01
    ora #$80
    sta.w $2115             ; a row: one word on each time; a column: 32
    rep #$20
    lda.l rnAddr,x
    sta.w $2116
    lda.l rnSrc,x
    sta.w $4302
    lda.l rnLen,x
    sta.w $4305
    sep #$20
    lda #$01
    sta.w $420B
    rep #$20
    inx
    inx
    txa
    cmp.l stRnEnd
    bcc stRun
    lda.w #0
    sta.l rnN
    sta.l rnHead
    sta.l wrN
stWordsDone:
    ; ---- BG1 scroll (each register takes the low byte, then the high) ----
    sep #$20
    lda.l scrX
    sta.w $210D
    lda.l scrX+1
    sta.w $210D
    lda.l scrY
    sta.w $210E
    lda.l scrY+1
    sta.w $210E
stNoScroll:
    sep #$20
    plb
    plp
    rtl

; carry set if a copy may go now: the screen is off (forced blank), or the beam is on scanline 225-257
; (16-bit A and X/Y on entry and exit; X and Y kept)
stRoom:
    sep #$20
    lda.l mirrorINIDISP
    bmi stRoomYes
    lda.w $213F             ; (resets the counter's read flip-flop)
    lda.w $2137             ; latch the beam's position
    lda.w $213D
    xba
    lda.w $213D
    and #$01
    xba
    rep #$20
    cmp.w #225
    bcc stRoomNo
    cmp.w #STROOM_END
    bcs stRoomNo
    sec
    rts
stRoomNo:
    clc
    rts
stRoomYes:
    rep #$20
    sec
    rts

.ENDS
