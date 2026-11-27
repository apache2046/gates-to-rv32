# jal at the edges of its +-1 MiB range: offsets -1048576 and +1048572
# (the largest 4-aligned ones). Image size: 2 MiB + 4 bytes.
back:   nop
        .zero   1048572
        jal     x0, back                # offset -1048576
        jal     ra, fwd                 # offset +1048572
        .zero   1048568
fwd:    ret
