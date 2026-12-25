// prienc8 的测试台：256 种输入全部试一遍
`timescale 1ns/1ps
module tb_prienc8;
    logic [7:0] req;
    logic [2:0] idx;
    logic       valid;
    int         bad = 0;

    prienc8 dut (.req(req), .idx(idx), .valid(valid));

    // 标准答案换一种算法：从高到低找，找到第一个 1 就停。返回 {valid, idx}
    function automatic logic [3:0] model(input logic [7:0] r);
        for (int i = 7; i >= 0; i--)
            if (r[i]) return {1'b1, i[2:0]};
        return 4'b0000;
    endfunction

    logic       want_valid;
    logic [2:0] want_idx;

    initial begin
        $dumpfile("build/prienc8.vcd");
        $dumpvars(0, tb_prienc8);
        for (int v = 0; v < 256; v++) begin
            req = v[7:0];
            {want_valid, want_idx} = model(req);
            #10;
            if (valid !== want_valid || idx !== want_idx) begin
                if (bad < 3)
                    $display("  req=%b：valid=%b idx=%0d，应当是 valid=%b idx=%0d", req, valid, idx, want_valid, want_idx);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  prienc8：256 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  prienc8：256 种输入全部正确");
        $finish;
    end
endmodule
