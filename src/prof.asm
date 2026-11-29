;---------------------------------------------------------------------------------
; A cheap profiler mark (only in a -DPROFILE build's C; harmless otherwise): adds the scanlines since the last mark
; to profSum[last mark] (u32), then makes k the last mark. Lines are counted from the start of VBlank, so a frame
; boundary in between adds 262.
; void profMarkA(u8 k)
;---------------------------------------------------------------------------------
.include "hdr.asm"

.BASE $00
.RAMSECTION ".profram" BANK $7E SLOT 2
profSumA DSB 4*32
pfT      DSB 2
pfVb     DSB 2
pfK      DSB 2
pfNow    DSB 2
.ENDS

.ifdef FASTROM
.BASE $80
.else
.BASE $00
.endif

.SECTION ".prof_text" SUPERFREE

profMarkA:
    php
    phb
    phx
    sep #$20
    lda #$00
    pha
    plb                     ; registers
    lda.w $213F             ; reset the flip-flop
    lda.w $2137             ; latch
    lda.w $213D
    xba
    lda.w $213D
    and #$01
    xba
    rep #$30
    ; t = l >= 225 ? l - 225 : l + 37
    cmp.w #225
    bcc +
    sec
    sbc.w #225
    bra ++
+   clc
    adc.w #37
++  sta.l pfNow
    ; elapsed = t - pfT, mod 262 (a section is taken to be shorter than a frame)
    lda.l pfNow
    sec
    sbc.l pfT
    bpl +
    clc
    adc.w #262
+   pha
    lda.l pfK
    asl a
    asl a
    tax
    pla
    clc
    adc.l profSumA,x
    sta.l profSumA,x
    lda.l profSumA+2,x
    adc.w #0
    sta.l profSumA+2,x
    lda.l snes_vblank_count
    sta.l pfVb
    lda.l pfNow
    sta.l pfT
    lda 8,s                 ; k (above php, phb, phx and the return address)
    and.w #$00FF
    sta.l pfK
    plx
    plb
    plp
    rtl

.ENDS
