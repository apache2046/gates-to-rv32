// 量断言的代价：同一个 FIFO 跑几百万个周期，不挂检查、挂寄存器写法的检查器、挂并发断言，各要多少时间
`timescale 1ns/1ps
module tb_cost;
    localparam int WIDTH = 32, DEPTH = 16;
    logic             clk, rst, in_valid, in_ready, out_valid, out_ready;
    logic [WIDTH-1:0] in_data, out_data, lfsr;
    int               cyc, n;

    fifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);

`ifdef REG
    hs_checker #(.WIDTH(WIDTH)) hs_in  (.clk(clk), .rst(rst), .valid(in_valid),  .ready(in_ready),  .data(in_data));
    hs_checker #(.WIDTH(WIDTH)) hs_out (.clk(clk), .rst(rst), .valid(out_valid), .ready(out_ready), .data(out_data));
    fifo_chk   #(.WIDTH(WIDTH), .DEPTH(DEPTH)) chk (.*, .count());
`endif
`ifdef SVA
    default clocking @(posedge clk); endclocking
    default disable iff (rst);
    i_hold: assert property (in_valid && !in_ready |=> in_valid);
    i_data: assert property (in_valid && !in_ready |=> $stable(in_data));
    o_hold: assert property (out_valid && !out_ready |=> out_valid);
    o_data: assert property (out_valid && !out_ready |=> $stable(out_data));
    w_full: assert property (!in_ready |-> out_valid);
    w_drop: assert property (!in_ready && !out_ready |=> !in_ready);
    w_soon: assert property ($rose(in_valid && in_ready) |=> ##[0:1] out_valid);
`endif

    // 激励也写成电路的样子：一个移位寄存器，占用低，时间基本都花在设计和检查上
    always_ff @(posedge clk) begin
        cyc <= cyc + 1;
        if (rst) begin
            lfsr     <= 32'h1;
            in_valid <= 1'b0;
        end else begin
            lfsr <= {lfsr[30:0], lfsr[31] ^ lfsr[21] ^ lfsr[1] ^ lfsr[0]};
            if (!in_valid || in_ready) begin
                in_valid <= lfsr[3] | lfsr[9];
                in_data  <= lfsr;
            end
        end
    end
    assign out_ready = lfsr[5] | lfsr[12];

    initial begin
        clk = 1'b0;
        rst = 1'b1;
        n   = 1000000;
        void'($value$plusargs("n=%d", n));
        #21 rst = 1'b0;
        #(10 * n) $display("PASS  cost：%0d 个周期", n);
        $finish;
    end
    always #5 clk = ~clk;
endmodule
