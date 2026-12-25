// 什么时候改输入？en 高 4 次、每次一个周期，按理应当数到 4。运行时用 +how= 选一种写法
`timescale 1ns/1ps
module tb_drive;
    logic       clk = 1'b0;
    logic       rst = 1'b1, en = 1'b0;
    logic [3:0] q;
    int         how = 0;

    counter dut (.clk(clk), .rst(rst), .en(en), .q(q));

    always #5 clk = ~clk;

    initial begin
        void'($value$plusargs("how=%d", how));
        $dumpfile("build/drive.vcd");
        $dumpvars(0, tb_drive);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 8; i++) begin
            case (how)
                0: begin @(posedge clk);     en  = ~en; end      // 沿上，阻塞赋值
                1: begin @(posedge clk);     en <= ~en; end      // 沿上，非阻塞赋值
                2: begin @(posedge clk); #1; en  = ~en; end      // 沿后 1 ns
                default: begin @(negedge clk); en = ~en; end     // 下降沿
            endcase
        end
        repeat (2) @(negedge clk);
        $display("数到 %0d", q);
        $finish(0);
    end
endmodule
