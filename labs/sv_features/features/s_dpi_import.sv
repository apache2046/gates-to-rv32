// @title DPI-C：在 SystemVerilog 里调用 C 函数
// @c     s_dpi_import.c
module tb;
    `include "check.svh"
    import "DPI-C" function int    c_popcount(input int unsigned x);
    import "DPI-C" function real   c_half(input real x);
    import "DPI-C" function string c_name(input int k);
    import "DPI-C" function void   c_swap(inout int a, inout int b);
    import "DPI-C" function int    c_sum(input byte unsigned d []);
    int a = 1, b = 2;
    byte unsigned d [] = '{8'd10, 8'd20, 8'd200};
    initial begin
        `CHECK(c_popcount(32'hF0F0_0001), 9)
        `CHECK((c_half(5.0) == 2.5), 1'b1)
        `CHECKS(c_name(1), "one")
        c_swap(a, b);
        `CHECK(a, 2) `CHECK(b, 1)
        `CHECK(c_sum(d), 230)
        `DONE
    end
endmodule
