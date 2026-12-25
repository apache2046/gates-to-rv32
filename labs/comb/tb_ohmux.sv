// ohmux 的测试台。只在约定的范围里试：hot 恰好一位为 1
`timescale 1ns/1ps
module tb_ohmux;
    logic [3:0][7:0] d;
    logic [3:0]      hot;
    logic [7:0]      y;

    ohmux dut (.d(d), .hot(hot), .y(y));

    initial begin
        d = {8'h43, 8'h32, 8'h21, 8'h10};
        for (int i = 0; i < 4; i++) begin
            hot = 4'b0001 << i;
            #10;
            if (y !== d[i]) begin
                $display("FAIL  ohmux：hot=%b 时 y=%h，应当是 %h", hot, y, d[i]);
                $fatal(1);
            end
        end
        $display("PASS  ohmux：四路都选得对");
        $finish;
    end
endmodule
