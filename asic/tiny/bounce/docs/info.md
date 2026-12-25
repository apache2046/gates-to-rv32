<!---
This file is used to generate your project datasheet. Please fill in the information below and delete any unused sections.
-->

## How it works

It draws a 640 x 480 picture at 60 frames per second on a VGA monitor. A sign that says "RV32" moves diagonally over the screen, turns around when it
hits an edge, and changes its colour each time. `ui_in[1:0]` selects the background (black, checkerboard, XOR texture, colour bars), `ui_in[3:2]` the speed
(1 to 4 pixels per frame), `ui_in[7]` stops the movement.

There is no memory: the position of the current pixel, the position of the sign and the bitmap of the letters are enough to compute every pixel on the fly.

## How to test

Set the clock to 25.175 MHz (25 MHz works too), connect the Tiny VGA Pmod to the output connector, reset the design. The sign starts at (100, 60).

## External hardware

[Tiny VGA Pmod](https://github.com/mole99/tiny-vga) and a VGA monitor.
