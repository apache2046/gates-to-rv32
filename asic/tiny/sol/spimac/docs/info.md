## How it works

An SPI peripheral (mode 0). The host sends pairs of signed bytes; the chip multiplies each pair and adds the product to a 24-bit accumulator.

## How to test

Clock 50 MHz, SCK up to 5 MHz. Send `80` to clear, `01 a b a b ...` to accumulate, `02 00 00 00` to read the sum (most significant byte first).

## External hardware

Any SPI host, for example the RP2040 on the demo board.
