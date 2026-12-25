// byteen 的测试台：16 种输入，对照手填的表
`timescale 1ns/1ps
module tb_byteen;
    logic [1:0] size, addr;
    logic [3:0] be, want_be;
    logic       bad, want_bad;
    int         errors = 0;

    byteen dut (.size(size), .addr(addr), .be(be), .bad(bad));

    // 下标是 {size, addr}，内容是 {bad, be}
    localparam logic [4:0] WANT [16] = '{
        5'b0_0001, 5'b0_0010, 5'b0_0100, 5'b0_1000,
        5'b0_0011, 5'b1_0000, 5'b0_1100, 5'b1_0000,
        5'b0_1111, 5'b1_0000, 5'b1_0000, 5'b1_0000,
        5'b1_0000, 5'b1_0000, 5'b1_0000, 5'b1_0000};

    initial begin
        for (int i = 0; i < 16; i++) begin
            {size, addr} = i[3:0];
            {want_bad, want_be} = WANT[i];
            #10;
            if (bad !== want_bad || be !== want_be) begin
                if (errors < 5)
                    $display("  size=%0d addr=%0d：bad=%b be=%b，应当是 bad=%b be=%b", size, addr, bad, be, want_bad, want_be);
                errors++;
            end
        end
        if (errors != 0) begin
            $display("FAIL  byteen：16 种输入里有 %0d 种不对", errors);
            $fatal(1);
        end
        $display("PASS  byteen：16 种输入全部正确");
        $finish;
    end
endmodule
