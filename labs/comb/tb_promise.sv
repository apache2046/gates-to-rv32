// 故意违约：hot 先给两位同时为 1，再给全 0。看仿真器会不会说话
`timescale 1ns/1ps
module tb_promise;
    logic [3:0][7:0] d;
    logic [3:0]      hot;
    logic [7:0]      y;

    ohmux dut (.d(d), .hot(hot), .y(y));

    initial begin
        d = {8'h43, 8'h32, 8'h21, 8'h10};
        hot = 4'b0100; #10 $display("hot=%b  y=%h", hot, y);
        if ($test$plusargs("none")) begin
            hot = 4'b0000; #10 $display("hot=%b  y=%h   一位都不是 1", hot, y);
        end else begin
            hot = 4'b0110; #10 $display("hot=%b  y=%h   两位同时为 1", hot, y);
        end
        $finish;
    end
endmodule
