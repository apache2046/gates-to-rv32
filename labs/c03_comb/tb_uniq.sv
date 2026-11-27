// 前两组输入守约，第三组故意违约：grant 里有两位同时为 1
`timescale 1ns/1ps
module tb_uniq;
    logic [2:0] grant;
    logic [1:0] idx;

    uniq dut (.*);

    initial begin
        grant = 3'b001; #10; $display("grant=%b  idx=%0d", grant, idx);
        grant = 3'b100; #10; $display("grant=%b  idx=%0d", grant, idx);
        grant = 3'b110; #10; $display("grant=%b  idx=%0d   <- 不是独热码", grant, idx);
        $finish;
    end
endmodule
