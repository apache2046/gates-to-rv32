HW_xip   = -GHAS_SPI=1
PLUS_xip = --flash $(B)/spin.bin@0x20000
# 运行之前先把 flash 里的那一份编译出来
run-xip wave-xip: $(B)/spin.bin
$(B)/spin.bin: sw/apps/xip/flash/spin.c sw/apps/xip/spin.h sw/apps/xip/app.mk | $(B)
	$(CROSS)gcc -march=rv32imac -mabi=ilp32 -Os -ffreestanding -nostdlib -Wl,-Ttext=0x20020000 -Wl,-e,spin $< -o $(B)/spin.elf
	$(CROSS)objcopy -O binary -j .text $(B)/spin.elf $@
