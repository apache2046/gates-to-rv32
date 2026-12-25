## How it works

An 8-bit counter. While `ui_in[0]` is high it adds one on every rising clock edge; after 255 it starts again from 0.
Pulling `rst_n` low sets it back to 0. The value is shown on `uo_out[7:0]`.

## How to test

Set a slow clock (for example 10 Hz), release the reset, and set `ui_in[0]` high. The outputs count up in binary.
Set `ui_in[0]` low and the value stays where it is.

## External hardware

None
