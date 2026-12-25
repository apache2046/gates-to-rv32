// @title DPI-C 反过来：C 代码调用 SystemVerilog 的函数
// @c     s_dpi_export.c
module tb;
    `include "check.svh"
    export "DPI-C" function sv_square;
    import "DPI-C" context function int c_sum_of_squares(input int n);
    int calls = 0;
    function int sv_square(input int x);
        calls++;
        return x * x;
    endfunction
    initial begin
        `CHECK(c_sum_of_squares(4), 30)
        `CHECK(calls, 4)
        `DONE
    end
endmodule
