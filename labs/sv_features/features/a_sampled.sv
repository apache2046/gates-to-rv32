// @title $rose、$fell、$stable、$changed
module tb;
    `include "check.svh"
    `include "clock.svh"
    localparam logic [0:15] X = 16'b0110_1000_0000_0000;
    logic x;
    int   r = 0, f = 0, c = 0, s = 0;
    assign x = X[cyc];
    c1: cover property (@(posedge clk) cyc > 0 && $rose(x))    r++;
    c2: cover property (@(posedge clk) cyc > 0 && $fell(x))    f++;
    c3: cover property (@(posedge clk) cyc > 0 && $changed(x)) c++;
    c4: cover property (@(posedge clk) cyc > 0 && $stable(x))  s++;
    initial begin
        #158 `CHECK(r, 2) `CHECK(f, 2) `CHECK(c, 4) `CHECK(s, 11)
        `DONE
    end
endmodule
