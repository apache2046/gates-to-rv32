## How it works

A tune is stored as a small table of half periods. A beat counter steps through it; a second counter makes the square wave.
An independent 8-bit PWM makes the LED breathe.

## How to test

Set the clock to 100 kHz, pull `ui_in[0]` high and listen on `uio_out[7]`.

## External hardware

Tiny Tapeout Audio Pmod (or a small speaker behind a low-pass filter) on `uio[7]`, one LED on `uo[0]`.
