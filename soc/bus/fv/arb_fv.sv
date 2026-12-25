// arb_rr 的形式验证：4 个请求者，其中第 3 个是“急的”。
module arb_fv (
    input logic       clk,
    input logic       rst,
    input logic [3:0] req,
    input logic       take
);
    localparam logic [3:0] URGENT = 4'b1000;
    logic [3:0] grant;
    arb_rr #(.N(4), .URGENT(URGENT)) dut (.*);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // 一直举着请求的人，最多眼看着别人拿到几次？急的那位不算：它插队是说好了的
    logic [1:0] missed [3];
    for (genvar i = 0; i < 3; i++) begin : g
        always_ff @(posedge clk) begin
            if (rst || !req[i] || (take && grant[i]))       missed[i] <= 2'd0;
            else if (take && (grant & ~URGENT) != 4'd0)     missed[i] <= missed[i] + 2'd1;
        end
        always @(posedge clk) if (!rst) fair: assert (missed[i] <= 2'd2);
    end

    always @(posedge clk) if (!rst) begin
        onehot: assert ((grant & (grant - 4'd1)) == 4'd0);
        real_:  assert ((grant & ~req) == 4'd0);
        some:   assert ((grant == 4'd0) == (req == 4'd0));
        urgent: assert (!req[3] || grant == 4'b1000);
    end
    always @(posedge clk) if (!rst) c_wait: cover (missed[0] == 2'd2 && grant[0]);

`ifdef INVARIANTS
    // 归纳用：last 是独热的；上次给到了谁，决定了等着的人最多已经错过几次
    always @(posedge clk) if (!rst) begin
        i_last: assert (dut.last != 4'd0 && (dut.last & (dut.last - 4'd1)) == 4'd0);
        i_first: assert (!dut.last[3] || {missed[0], missed[1], missed[2]} == 6'd0);        // 只有刚复位时 last 才是第 3 位
        i_m0:   assert (missed[0] == 2'd0 || (!dut.last[0] && (dut.last[1] ? missed[0] <= 2'd1 : missed[0] <= 2'd2)));
        i_m1:   assert (missed[1] == 2'd0 || (!dut.last[1] && (dut.last[2] ? missed[1] <= 2'd1 : missed[1] <= 2'd2)));
        i_m2:   assert (missed[2] == 2'd0 || (!dut.last[2] && (dut.last[0] ? missed[2] <= 2'd1 : missed[2] <= 2'd2)));
    end
`endif
endmodule
