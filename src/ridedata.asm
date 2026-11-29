; Stage 19: the Mode 7 bus ride's data, drawn by tools/mode7map.py
.include "hdr.asm"

.section ".ride0" superfree
ride_m70:
.incbin "data/ride.m70"
.ends

.section ".ride1" superfree
ride_m71:
.incbin "data/ride.m71"
.ends

; (the HDMA reads its tables straight from here, so they're all in one bank)
.section ".ride2" superfree
ride_hdm:
.incbin "data/ride.hdm"
ride_pal:
.incbin "data/ride.pal"
ridefont_chr:
.incbin "data/ridefont.chr"
ridebus_chr:
.incbin "data/ridebus.chr"
ridebus_pal:
.incbin "data/ridebus.pal"
.ends
