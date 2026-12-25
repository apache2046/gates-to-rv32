// mbus_ram 的形式验证：求解器任选一个字盯住不放，每次读它，读到的必须是最后一次写进去的，一个字节一个字节地比。
module ram_fv #(
    parameter int LATENCY = 1
) (
    input logic                       clk,
    input logic                       rst,
    input logic [mbus_pkg::REQ_W-1:0] req_i,
    input logic [2:0]                 spot            // 盯住的字；整个过程不变
);
    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic [3:0]     m_bad;
    logic [4:0]     s_bad;
    assign req = req_i;
    mbus_ram   #(.WORDS(8), .LATENCY(LATENCY)) dut (.*);
    mbus_rules rm (.*);

    logic       started = 1'b0;
    logic [2:0] spot_was;
    always_ff @(posedge clk) begin
        started  <= 1'b1;
        spot_was <= spot;
    end
    always @(posedge clk) begin
        if (!started) assume (rst);
        if (started)  assume (spot == spot_was);
    end

    // 参照模型：盯住的那个字现在应当是多少；没写过的字节不知道
    logic        fire_a, fire_w;
    logic [2:0]  base, w_word, r_word;
    logic [31:0] truth;
    logic [3:0]  known;
    assign fire_a = req.a_valid && rsp.a_ready;
    assign fire_w = req.w_valid && rsp.w_ready;
    assign w_word = base + rm.w_cnt[2:0];
    assign r_word = base + rm.r_cnt[2:0];
    always_ff @(posedge clk) begin
        if (fire_a) base <= req.a_addr[4:2];
        if (!started) known <= 4'd0;                     // 复位之前的那个周期，状态是随便什么，不能算数
        else if (fire_w && w_word == spot)
            for (int i = 0; i < 4; i++)
                if (req.w_strb[i]) begin
                    truth[8*i +: 8] <= req.w_data[8*i +: 8];
                    known[i]        <= 1'b1;
                end
    end

    logic [31:0] care;                                   // 已知的那几个字节
    assign care = {{8{known[3]}}, {8{known[2]}}, {8{known[1]}}, {8{known[0]}}};
    always @(posedge clk) if (!rst) begin
        env:  assume (m_bad == 4'd0);
        rule: assert (s_bad == 5'd0);
        if (rsp.r_valid && !rm.is_write && r_word == spot) data: assert (((rsp.r_data ^ truth) & care) == 32'd0);
        c_read: cover (rsp.r_valid && rsp.r_last && rm.len == 8'd3 && known == 4'hf && r_word == spot && !rm.is_write);
    end

`ifdef INVARIANTS
    // ── 归纳证明用的不变式 ──
    localparam logic [2:0] IDLE = 3'd0, WAIT = 3'd1, READ = 3'd2, WRITE = 3'd3, DONE = 3'd4;        // 和 mbus_ram.sv 里 enum 的次序一致
    logic [31:0] cell_;
    logic        reading;
    assign cell_   = dut.mem[spot];
    assign reading = (dut.state == READ) || (dut.state == WAIT && !dut.is_write);
    always @(posedge clk) if (started) begin                 // 复位期间也成立：复位不动存储器的内容
        i_mem:  assert (((cell_ ^ truth) & care) == 32'd0);                                         // 存储器里的，就是最后一次写进去的
        i_hand: assert (!(reading && dut.addr == spot) || ((dut.rdata ^ truth) & care) == 32'd0);    // 手里拿着的那个字也是
        i_code: assert (dut.state <= DONE && (dut.state == IDLE) == !rm.busy);
        i_dir:  assert (!rm.busy || dut.is_write == rm.is_write);
        i_free: assert (rm.busy || {rm.w_cnt, rm.r_cnt, rm.w_all, rm.is_write} == 20'd0);
        i_wait: assert (dut.state != WAIT || (LATENCY > 1 && dut.cnt >= 1 && int'(dut.cnt) < LATENCY));
        if (reading) begin
            i_r1: assert (!rm.is_write && rm.r_cnt <= {1'b0, rm.len} && {1'b0, dut.left} == {1'b0, rm.len} - rm.r_cnt && dut.addr == r_word);
            i_r2: assert (dut.state == READ || rm.r_cnt == 9'd0);
        end
        if (dut.state == WRITE)                                    i_w1: assert (rm.is_write && !rm.w_all && dut.addr == w_word && int'(dut.cnt) == LATENCY - 1);
        if (dut.state == DONE || (dut.state == WAIT && !reading))  i_w2: assert (rm.is_write && rm.w_all);
        i_hold: assert (!rm.r_wait || ((dut.state == READ || dut.state == DONE) && rm.r_was == rm.r_now));
    end
`endif
endmodule
