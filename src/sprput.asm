;---------------------------------------------------------------------------------
; One sprite into the OAM buffer (stage 16: speed).
;
; Every moving thing on screen goes through sprPut every frame (cars, birds, enemies, pickups, the HUD's sprites),
; and as C (with oamSet's eight arguments behind it) each call cost more than a scanline. On a real SNES the cars
; on Broad Street pushed the frame past 1/60 s and the game slowed down. This writes the four OAM bytes and the
; size/x-high bits straight into oamMemory, which PVSnesLib's VBlank copies to the PPU as before.
;
; void sprPut(u8 slot, u8 large, s16 x, s16 y, u8 prio, u8 flip, u16 tile, u8 pal)
;   flip: horizontal (as oamSet's hflip). Marks oamShown[slot] = large + 1 (main.c), so sprHide still works.
;---------------------------------------------------------------------------------

.include "hdr.asm"

.BASE $00
.RAMSECTION ".sprputram" BANK $7E SLOT 2
spSlot DSB 2
.ENDS

.ifdef FASTROM
.BASE $80
.else
.BASE $00
.endif

.SECTION ".sprput_text" SUPERFREE

; per slot within its high-table byte: clear its two bits; the size bit (large) and the x ninth bit, by slot & 3
spHiClr:
    .db $fc, $f3, $cf, $3f
spHiLarge:
    .db $02, $08, $20, $80
spHiX9:
    .db $01, $04, $10, $40

sprPut:
    php
    phb
    phx
    phy
    sep #$20
    lda #$7E
    pha
    plb                     ; oamMemory is in bank $7E
    rep #$30
    ; args: slot 10,s  large 11,s  x 12,s  y 14,s  prio 16,s  flip 17,s  tile 18,s  pal 20,s
    lda 10,s
    and.w #$00FF
    sta.l spSlot
    asl a
    asl a
    tax                     ; X = slot * 4
    sep #$20
    lda 12,s                ; x, low byte
    sta.w oamMemory,x
    lda 14,s                ; y, low byte
    sta.w oamMemory+1,x
    lda 18,s                ; tile, low byte
    sta.w oamMemory+2,x
    ; attribute: v h o o p p p c = (flip << 6) | (prio << 4) | (pal << 1) | tile bit 8
    lda 20,s
    asl a
    sta.w oamMemory+3,x
    lda 16,s
    asl a
    asl a
    asl a
    asl a
    ora.w oamMemory+3,x
    sta.w oamMemory+3,x
    lda 17,s
    beq +
    lda.w oamMemory+3,x
    ora #$40
    sta.w oamMemory+3,x
+   lda 19,s                ; tile, high byte: its bit 0
    and #$01
    ora.w oamMemory+3,x
    sta.w oamMemory+3,x
    ; shown (main.c's bookkeeping): large + 1
    rep #$20
    lda.l spSlot
    tax
    sep #$20
    lda 11,s
    beq +
    lda #1
+   inc a
    sta.l oamShown,x
    ; the high table: byte 512 + slot / 4, two bits at (slot & 3) * 2
    rep #$20
    txa
    lsr a
    lsr a
    clc
    adc.w #512
    tay
    txa
    and.w #$0003
    tax                     ; X = slot & 3
    sep #$20
    lda.w oamMemory,y
    and.l spHiClr,x
    sta.w oamMemory,y
    lda 11,s                ; large: the size bit
    beq +
    lda.w oamMemory,y
    ora.l spHiLarge,x
    sta.w oamMemory,y
+   lda 13,s                ; x's ninth bit
    and #$01
    beq +
    lda.w oamMemory,y
    ora.l spHiX9,x
    sta.w oamMemory,y
+   rep #$20
    ply
    plx
    plb
    plp
    rtl

.ENDS

;---------------------------------------------------------------------------------
; A whole vehicle: n 32 px pieces, four large sprites each, from slot0 on (stage 16: Broad Street's cars and bus
; were 20 sprites through two C calls each, a large share of the frame on their own).
;
; void carSprites(u8 slot0, s16 sx, s16 sy, u8 n, u8 flip)
;   slot0 is a multiple of 4, so each piece's four sprites share one byte of the OAM high table.
;   tiles: carTq[4 * piece + quarter] (life.c fills it), drawn facing right; flip mirrors it (pieces in the other
;   order, each piece's halves swapped, every sprite h-flipped). Priority 2, palette 7. A sprite off the screen
;   goes below it (y 224).
;---------------------------------------------------------------------------------

.BASE $00
.RAMSECTION ".carspram" BANK $7E SLOT 2
carTq  DSB 24
cpEnd  DSB 2    ; OAM byte offset past the last piece
cpX0   DSB 2    ; this piece's left edge
cpTi   DSB 2    ; carTq index (bytes) of this piece's first quarter
cpTs   DSB 2    ; and the step to the next piece's (+8, or -8 flipped)
cpA    DSB 2    ; the attribute without the tile's bit 8
cpH0   DSB 2    ; the x offset of quarters 0 and 2 (0, or 16 flipped)
cpYT   DSB 2    ; the top row's y on screen (224 if off it)
cpYB   DSB 2    ; the bottom row's
cpXL   DSB 2    ; this piece's left column's x, and
cpXR   DSB 2    ; its right one's
cpVL   DSB 2    ; 0 if the left column is off the screen
cpVR   DSB 2
cpHi   DSB 2
.ENDS

.ifdef FASTROM
.BASE $80
.else
.BASE $00
.endif

.SECTION ".carsprites_text" SUPERFREE

;---------------------------------------------------------------------------------
; void carTiles(u16 *src)  -- 12 words (the longest vehicle's tiles) into carTq (stage 17)
carTiles:
    php
    phb
    sep #$20
    lda 8,s                 ; src's bank
    pha
    plb
    rep #$30
    lda 6,s
    tax
.REPEAT 12 INDEX CTI
    lda.w CTI*2,x
    sta.l carTq+CTI*2
.ENDR
    plb
    plp
    rtl

;---------------------------------------------------------------------------------
; u8 sprAny(u8 first, u8 n)  -- is any of these n slots shown (oamShown)? (stage 17)
sprAny:
    php
    rep #$30
    lda 5,s
    and.w #$00FF
    tax
    lda 6,s
    and.w #$00FF
    tay
    sep #$20
-   lda.l oamShown,x
    bne +
    inx
    dey
    bne -
    rep #$20
    lda.w #0
    bra saSprOut
+   rep #$20
    lda.w #1
saSprOut:
    sta.l tcc__r0
    plp
    rtl

; is the 16 px column at A on the screen? A = 1 or 0
cpOnX:
    clc
    adc.w #16
    cmp.w #273
    lda.w #0
    bcs +
    inc a
+   rts

carSprites:
    php
    phb
    phx
    phy
    sep #$20
    lda #$7E
    pha
    plb
    rep #$30
    ; args: slot0 10,s  sx 11,s  sy 13,s  n 15,s  flip 16,s
    lda 11,s
    sta.w cpX0
    ; the rows (both off if either... no: each on its own)
    lda 13,s
    sta.w cpYT
    clc
    adc.w #16
    cmp.w #241
    bcc +
    lda.w #224
    sta.w cpYT
+   lda 13,s
    clc
    adc.w #16
    sta.w cpYB
    clc
    adc.w #16
    cmp.w #241
    bcc +
    lda.w #224
    sta.w cpYB
+   lda.w #$2E              ; priority 2, palette 7
    sta.w cpA
    stz.w cpTi
    stz.w cpH0
    lda.w #8
    sta.w cpTs
    lda 16,s
    and.w #$00FF
    beq +
    lda.w #$6E              ; h-flipped
    sta.w cpA
    lda.w #16
    sta.w cpH0
    lda 15,s                ; the last piece first: (n - 1) * 8
    and.w #$00FF
    dec a
    asl a
    asl a
    asl a
    sta.w cpTi
    lda.w #-8
    sta.w cpTs
+   lda 10,s
    and.w #$00FF
    asl a
    asl a
    tax                     ; X = OAM byte offset of slot0
    lda 15,s
    and.w #$00FF
    asl a
    asl a
    asl a
    asl a                   ; n * 16 bytes of OAM
    sta.w cpEnd
    txa
    clc
    adc.w cpEnd
    sta.w cpEnd
cpPiece:
    ; this piece's columns
    lda.w cpX0
    clc
    adc.w cpH0
    sta.w cpXL
    jsr cpOnX
    sta.w cpVL
    lda.w cpH0
    eor.w #16
    clc
    adc.w cpX0
    sta.w cpXR
    jsr cpOnX
    sta.w cpVR
    ; the high-table byte: all four large (bits 1, 3, 5, 7), x's ninth bits for the right and left columns
    lda.w #$AA
    sta.w cpHi
    lda.w cpXL+1
    and.w #1
    beq +
    lda.w cpHi
    ora.w #$11              ; quarters 0 and 2
    sta.w cpHi
+   lda.w cpXR+1
    and.w #1
    beq +
    lda.w cpHi
    ora.w #$44              ; quarters 1 and 3
    sta.w cpHi
+   ldy.w cpTi
    ; quarter 0: left, top
    lda.w cpXL
    sta.w oamMemory,x       ; (x low, and y overwritten next)
    lda.w cpVL
    beq +
    lda.w cpYT
    bra ++
+   lda.w #224
++  sep #$20
    sta.w oamMemory+1,x
    rep #$20
    lda.w carTq,y
    sep #$20
    sta.w oamMemory+2,x
    xba
    and #$01
    ora.w cpA
    sta.w oamMemory+3,x
    rep #$20
    ; quarter 1: right, top
    lda.w cpXR
    sta.w oamMemory+4,x
    lda.w cpVR
    beq +
    lda.w cpYT
    bra ++
+   lda.w #224
++  sep #$20
    sta.w oamMemory+5,x
    rep #$20
    lda.w carTq+2,y
    sep #$20
    sta.w oamMemory+6,x
    xba
    and #$01
    ora.w cpA
    sta.w oamMemory+7,x
    rep #$20
    ; quarter 2: left, bottom
    lda.w cpXL
    sta.w oamMemory+8,x
    lda.w cpVL
    beq +
    lda.w cpYB
    bra ++
+   lda.w #224
++  sep #$20
    sta.w oamMemory+9,x
    rep #$20
    lda.w carTq+4,y
    sep #$20
    sta.w oamMemory+10,x
    xba
    and #$01
    ora.w cpA
    sta.w oamMemory+11,x
    rep #$20
    ; quarter 3: right, bottom
    lda.w cpXR
    sta.w oamMemory+12,x
    lda.w cpVR
    beq +
    lda.w cpYB
    bra ++
+   lda.w #224
++  sep #$20
    sta.w oamMemory+13,x
    rep #$20
    lda.w carTq+6,y
    sep #$20
    sta.w oamMemory+14,x
    xba
    and #$01
    ora.w cpA
    sta.w oamMemory+15,x
    ; the high table byte (512 + slot0/4 = 512 + X/16), and shown (large) for the four slots
    rep #$20
    txa
    lsr a
    lsr a
    tay                     ; Y = slot
    lsr a
    lsr a
    phx
    tax
    sep #$20
    lda.w cpHi
    sta.w oamMemory+512,x
    lda #2
    sta.w oamShown,y
    sta.w oamShown+1,y
    sta.w oamShown+2,y
    sta.w oamShown+3,y
    rep #$20
    plx
    ; next piece
    txa
    clc
    adc.w #16
    tax
    lda.w cpX0
    clc
    adc.w #32
    sta.w cpX0
    lda.w cpTi
    clc
    adc.w cpTs
    sta.w cpTi
    cpx.w cpEnd
    bcs +
    brl cpPiece
+   ply
    plx
    plb
    plp
    rtl

.ENDS
