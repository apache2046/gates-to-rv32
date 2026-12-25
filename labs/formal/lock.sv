// 密码锁：每个周期送进一个字节，连着四个都对，open 就变成 1。错一个就从头来。
// 密码没有直接写在代码里：每个字节先搅乱，再和表里的数比较。
module lock (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] key,
    output logic       open
);
    logic [1:0] step;                       // 已经对了几个
    logic [7:0] mixed, want;

    assign mixed = 8'(key * 8'd73) ^ {step, 6'h2C};

    always_comb begin
        case (step)
            2'd0:    want = 8'hE1;
            2'd1:    want = 8'h07;
            2'd2:    want = 8'h9A;
            default: want = 8'h52;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            step <= 2'd0;
            open <= 1'b0;
        end else if (!open) begin
            step <= (mixed == want) ? step + 2'd1 : 2'd0;
            open <= (mixed == want) && step == 2'd3;
        end
    end

`ifdef FORMAL
    // key 是输入，由求解器随便给。第一个周期必须复位
    logic first;
    initial first = 1'b1;
    always @(posedge clk) begin
        first <= 1'b0;
        if (first) assume (rst);
    end

    // 断言：“这把锁打不开”
`ifdef NAIVE
    always @(posedge clk) a_never_open: assert (!open);
`else
    always @(posedge clk) if (!first) a_never_open: assert (!open);
`endif
`endif
endmodule
