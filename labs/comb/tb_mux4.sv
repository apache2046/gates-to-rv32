// mux4 的测试台：四路各选一次，再检查“数据变了输出要跟、没选中的变了输出不许动”
`timescale 1ns/1ps
module tb_mux4;
    logic [7:0] d0, d1, d2, d3, y;
    logic [1:0] sel;

    mux4 dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .y(y));

    task automatic check(input logic [1:0] vsel, input logic [7:0] want);
        sel = vsel;
        #10;
        if (y !== want) begin
            $display("FAIL  mux4：sel=%0d 时 y=%h，应当是 %h", sel, y, want);
            $fatal(1);
        end
    endtask

    initial begin
        $dumpfile("build/mux4.vcd");
        $dumpvars(0, tb_mux4);
        d0 = 8'h10; d1 = 8'h21; d2 = 8'h32; d3 = 8'h43;
        check(2'd0, 8'h10);
        check(2'd1, 8'h21);
        check(2'd2, 8'h32);
        check(2'd3, 8'h43);
        d3 = 8'hAB; check(2'd3, 8'hAB);    // 选中的那一路变了：立刻跟上
        d0 = 8'hEE; check(2'd3, 8'hAB);    // 没选中的变了：不受影响
        $display("PASS  mux4：四路都选得对");
        $finish;
    end
endmodule
