;---------------------------------------------------------------------------------
; Clear the work RAM the game's variables live in, once at power-on.
;
; A SNES doesn't clear its WRAM at power-on, and PVSnesLib's start-up only clears one
; object's .bss, so every other variable starts as whatever the RAM held. With an
; emulator's tidy fill that hid bugs (an HDMA enable mask built from it switched on DMA
; channels nobody had set up); with the random contents of a real console the game
; might not even reach the title. This zeroes $7E:2000 up to the library's initialised
; data in bank $7F (globram.data, copied there by crt0, and malloc's heap after it),
; with DMA from a zero byte through the WRAM port. Low RAM ($0000-$1FFF: the stack,
; the direct-page registers, the library's own) is left alone. main() calls it first
; and then consoleInit() again, for the library's variables up here.
;---------------------------------------------------------------------------------

.include "hdr.asm"

.ifdef FASTROM
.BASE $80
.else
.BASE $00
.endif

.SECTION ".ramclear_text" SUPERFREE

rcqZero:
    .db 0

; void rcqClearRam(void)
rcqClearRam:
    php
    sep #$20
    rep #$10
    ; WRAM port address: $7E:2000
    lda #$00
    sta.l $002181
    lda #$20
    sta.l $002182
    lda #$00
    sta.l $002183
    ; channel 0: fixed source (rcqZero), one register ($2180)
    lda #$08
    sta.l $004300
    lda #$80
    sta.l $004301
    rep #$20
    lda.w #rcqZero
    sta.l $004302
    sep #$20
    lda.b #:rcqZero
    sta.l $004304
    rep #$20
    lda.w #$E000            ; $7E:2000-$7E:FFFF
    sta.l $004305
    sep #$20
    lda #$01
    sta.l $00420B
    ; the port carries on into bank $7F: $7F:0000 up to globram.data
    rep #$20
    lda.w #SECTIONSTART_globram.data
    beq +
    sta.l $004305
    sep #$20
    lda #$01
    sta.l $00420B
+
    plp
    rtl

.ENDS
