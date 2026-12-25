// 乘法器的测试台：RTL 和布线后的网表用同一份。随机数加几个边界值，和仿真器自己算的积比较。
`timescale 1ns/1ps
`ifndef HALF
`define HALF 5
`endif
module tb;
    localparam int W = 8;
    logic           clk = 1'b0;
    logic [W-1:0]   a = '0, b = '0;
    logic [2*W-1:0] p;

    mul dut (.*);

    always #`HALF clk = ~clk;

`ifdef SDF_FILE
    initial $sdf_annotate(`SDF_FILE, dut);
`endif

    string          vcd_file;
    logic [2*W-1:0] want1, want2;                  // 积要两个周期才出来，正确答案也排两拍队
    int             checks = 0, errors = 0;

    initial begin
        if ($value$plusargs("vcd=%s", vcd_file)) begin
            $dumpfile(vcd_file);
            $dumpvars(0, tb);
        end
        for (int i = 0; i < 1000; i++) begin
            @(posedge clk);
            #(0.2 * `HALF);                        // 输入在时钟沿之后不久变
            case (i)
                10:      {a, b} = {8'hFF, 8'hFF};
                11:      {a, b} = {8'h00, 8'hFF};
                12:      {a, b} = {8'h80, 8'h02};
                default: {a, b} = 16'($urandom);
            endcase
            @(negedge clk);
            if (i >= 3) begin
                checks++;
                if (p !== want2) begin
                    errors++;
                    if (errors <= 5) $display("第 %0d 组：得到 %h，应当是 %h", i, p, want2);
                end
            end
            want2 = want1;
            want1 = a * b;
        end
        if (errors == 0) $display("PASS  mul：%0d 次比较全部正确", checks);
        else             $display("FAIL  mul：%0d 次比较，%0d 次不对", checks, errors);
        $finish;
    end
endmodule
