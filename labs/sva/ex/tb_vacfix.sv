// 练习 vacfix 的测试台：+mode=0 守规矩，1 – 4 各破一条规矩
`timescale 1ns/1ps
module tb_vacfix;
    logic       clk = 1'b0, rst = 1'b1, valid = 1'b0, ready = 1'b0;
    logic [7:0] data = 8'h00;
    int         mode = 0;

    vacfix chk (.*);

    always #5 clk = ~clk;

    // 送一个字节，对方过 lat 个周期才收
    task automatic send(input logic [7:0] b, input int lat);
        @(negedge clk) valid = 1'b1; data = b; ready = (lat == 0);
        for (int k = 1; k <= lat; k++) begin
            @(negedge clk) ready = (k == lat);
            if (mode == 1 && lat == 4) valid = (k != 2);
            if (mode == 2 && lat == 4 && k == 2) data = ~data;
        end
        @(negedge clk) ready = 1'b0;
        valid = (mode == 3 && lat == 2);
        if (mode == 3 && lat == 2) begin
            @(negedge clk) ready = 1'b1;
            @(negedge clk) ready = 1'b0; valid = 1'b0;
        end
    endtask

    initial begin
        void'($value$plusargs("mode=%d", mode));
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int lat = 0; lat <= 6; lat++) send(8'(17 * lat + 3), lat);
        if (mode == 4) send(8'h5A, 7);
        repeat (12) @(negedge clk);
        $display("END");
        $finish;
    end
endmodule
