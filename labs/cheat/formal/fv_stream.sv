// 形式验证的外壳：hs_reg、skid、fifo 端口一样，共用这一份
// 要证明的话：不丢、不多、不乱；输出守 valid / ready 的规矩
module fv_stream #(
    parameter int W     = 2,                    // 数据窄一点就够：这几个电路不看数据的内容
    parameter int DEPTH = 4                     // 里面最多装几个
) (
    input logic         clk,
    input logic         rst,
    input logic         in_valid,               // 外壳的输入没有人驱动：求解器想给什么就给什么
    input logic [W-1:0] in_data,
    input logic         out_ready
);
    logic         in_ready, out_valid;
    logic [W-1:0] out_data;
    `DUT #(.W(W)) dut (.clk, .rst, .in_valid, .in_ready, .in_data,
                      .out_valid, .out_ready, .out_data);

    // ── 从复位开始 ──
    logic started = 1'b0;                       // 第 0 个周期没有“上一个周期”
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);

    // ── 记住上一个周期 ──
    logic         in_wait, out_wait;            // 举着 valid，没有被收下
    logic [W-1:0] in_data_q, out_data_q;
    always_ff @(posedge clk) begin
        in_wait    <= !rst && in_valid && !in_ready;
        out_wait   <= !rst && out_valid && !out_ready;
        in_data_q  <= in_data;
        out_data_q <= out_data;
    end

    // ── 盯住一个：第 pick 个进去的，出来时也得是第 pick 个。pick 由求解器任选，所以每一个都查到了 ──
    (* anyconst *) logic [3:0] pick;
    logic [3:0]   n_in, n_out;                  // 数到 15 绕回 0：里面的个数远小于 16，不会认错
    logic [W-1:0] kept;                         // 第 pick 个进去的是什么
    always_ff @(posedge clk) begin
        if (rst) begin
            n_in  <= 4'd0;
            n_out <= 4'd0;
        end else begin
            if (in_valid && in_ready)   n_in  <= n_in + 4'd1;
            if (out_valid && out_ready) n_out <= n_out + 4'd1;
        end
        if (in_valid && in_ready && n_in == pick) kept <= in_data;
    end

    always_ff @(posedge clk) if (started && !rst) begin
        // 环境守的规矩：上游不许撤，也不许改
        if (in_wait) assume (in_valid && in_data == in_data_q);
        // 电路守的规矩
        if (out_wait) assert (out_valid && out_data == out_data_q);
        if (out_valid) assert (n_out != n_in);                          // 没进去过的，不许凭空出来
        if (out_valid && n_out == pick) assert (out_data == kept);      // 不丢、不重、不乱
        assert (4'(n_in - n_out) <= 4'(DEPTH));                         // 装不下就不许再收
        // 覆盖：这些情形真的走得到，上面的断言才不是空话
        cover (n_out == 4'd3 && !out_valid);                            // 出过三个，又空了
        cover (out_wait && in_wait);                                    // 两头同时被挡住
    end
endmodule
