// 练习 uart_chk 的测试台：六个发送器，各有自己的一串随机字节，各配一份你的检查器
`timescale 1ns/1ps
module tb_uart_chk;
    localparam int CPB = 4;
    logic clk = 1'b0, rst = 1'b1;

    always #5 clk = ~clk;

    for (genvar v = 0; v < 6; v++) begin : dut
        logic        valid, ready, tx;
        logic [7:0]  data;
        logic [15:0] lfsr;
        uart_dut #(.V(v), .CLKS_PER_BIT(CPB)) u (.clk(clk), .rst(rst), .valid(valid), .data(data), .ready(ready), .tx(tx));
        uart_chk #(.CPB(CPB)) chk (.clk(clk), .rst(rst), .valid(valid), .ready(ready), .data(data), .tx(tx));

        // 有时一个接一个，有时隔一会儿再来
        always_ff @(posedge clk) begin
            if (rst) begin
                lfsr  <= 16'hACE1;
                valid <= 1'b0;
                data  <= 8'h00;
            end else begin
                lfsr <= {lfsr[14:0], lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10]};
                if (!valid || ready) begin
                    valid <= lfsr[0] && (lfsr[4] || lfsr[9]);
                    data  <= lfsr[15:8];
                end
            end
        end
    end

    initial begin
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        repeat (4000) @(posedge clk);
        $display("END");
        $finish;
    end
endmodule
