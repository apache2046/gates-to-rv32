// 看停顿怎样往回传。同一个上游节奏、同一个出口节奏，接到三种缓冲上：三级 hsreg、一个 skid、一个 regslice
`timescale 1ns/1ps
module tb_stall;
    localparam int T = 16;                               // 一共走几个周期
    localparam logic [T-1:0] WANT = 16'b1111_1111_1111_0111;     // 从低位开始：第 3 个周期上游歇一次
    localparam logic [T-1:0] RDY  = 16'b1111_1110_0011_1111;     // 第 6 – 8 个周期，出口不收
    logic       clk = 1'b0;
    logic       rst, want, rdy;
    int         bad = 0;

    logic       p_iv, p_ir, p_ov, s_iv, s_ir, s_ov, r_iv, r_ir, r_ov;
    logic [7:0] p_id, p_od, s_id, s_od, r_id, r_od;
    logic       v1, v2, v3;                              // 三级里各有没有数
    logic [7:0] d1, d2, d3;
    logic [7:0] pn, sn, rn;                              // 三个出口各该收到第几个

    sender   u_p (.clk, .rst, .want, .valid(p_iv), .ready(p_ir), .data(p_id));
    chain #(.N(3)) pipe (.clk, .rst, .in_valid(p_iv), .in_ready(p_ir), .in_data(p_id), .out_valid(p_ov), .out_ready(rdy), .out_data(p_od));
    sender   u_s (.clk, .rst, .want, .valid(s_iv), .ready(s_ir), .data(s_id));
    skid     sk  (.clk, .rst, .in_valid(s_iv), .in_ready(s_ir), .in_data(s_id), .out_valid(s_ov), .out_ready(rdy), .out_data(s_od));
    sender   u_r (.clk, .rst, .want, .valid(r_iv), .ready(r_ir), .data(r_id));
    regslice rs  (.clk, .rst, .in_valid(r_iv), .in_ready(r_ir), .in_data(r_id), .out_valid(r_ov), .out_ready(rdy), .out_data(r_od));

    assign v1 = pipe.v[1];
    assign v2 = pipe.v[2];
    assign v3 = pipe.v[3];
    assign d1 = pipe.d[1];
    assign d2 = pipe.d[2];
    assign d3 = pipe.d[3];

    always #5 clk = ~clk;

    always @(posedge clk) begin
        if (rst) begin
            pn <= 8'd1; sn <= 8'd1; rn <= 8'd1;
        end else begin
            if (p_ov && rdy) begin pn <= pn + 1'b1; if (p_od !== pn) bad++; end
            if (s_ov && rdy) begin sn <= sn + 1'b1; if (s_od !== sn) bad++; end
            if (r_ov && rdy) begin rn <= rn + 1'b1; if (r_od !== rn) bad++; end
        end
    end

    initial begin
        $dumpfile("build/stall.vcd");
        $dumpvars(0, tb_stall);
        rst = 1'b1; want = 1'b0; rdy = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < T; t++) begin
            want = WANT[t]; rdy = RDY[t];
            @(negedge clk);
        end
        if (bad != 0) $fatal(1, "stall：有 %0d 个数不对", bad);
        if (pn < 8'd9 || sn < 8'd11 || rn < 8'd10) $fatal(1, "stall：收到的太少：%0d %0d %0d", pn - 1, sn - 1, rn - 1);
        $display("PASS  stall：三级 hsreg 收到 %0d 个，skid 收到 %0d 个，regslice 收到 %0d 个", pn - 1, sn - 1, rn - 1);
        $finish;
    end
endmodule
