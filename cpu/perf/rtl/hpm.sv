// 四个可以编程的性能计数器：mhpmcounter3 – 6，数什么由 mhpmevent3 – 6 决定。
// 规范给它们留好了编号，数哪些事由设计的人自己定。core_sys 原来让它们恒为 0，那也合法，只是没有用。
//
// 事件的编号（写进 mhpmevent 的值）：
//   1 – 4  这个周期没有退休指令，是因为  1 猜错  2 前端  3 等数和部件  4 存储器
//   5 – 8  发生了一次                    5 猜错  6 I-cache miss  7 D-cache miss  8 写回一行
// 1 – 4 合起来不重不漏：每个周期要么退休一条指令，要么恰好属于其中一类。
module hpm #(
    parameter int COUNTERS = 4
) (
    input  logic           clk,
    input  logic           rst,
    input  sys_pkg::perf_t ev,          // 核里每个周期送来一份：这个周期发生了什么
    input  logic [11:0]    num,         // 正在读写的 CSR
    input  logic           we,
    input  logic [31:0]    wdata,
    output logic [31:0]    rdata
);
    logic [15:0] pulse;                 // 事件编号 → 这个周期发生了没有
    always_comb begin
        pulse = '0;
        if (ev.stall)
            case (ev.why)
                sys_pkg::WHY_BRANCH:                    pulse[1] = 1'b1;
                sys_pkg::WHY_FRONT, sys_pkg::WHY_FETCH: pulse[2] = 1'b1;
                sys_pkg::WHY_DATA, sys_pkg::WHY_BUS:    pulse[4] = 1'b1;
                default:                                pulse[3] = 1'b1;
            endcase
        pulse[5] = ev.branch_wrong || ev.jump_wrong || ev.ret_wrong;
        pulse[6] = ev.ic_miss;
        pulse[7] = ev.dc_miss;
        pulse[8] = ev.dc_writeback;
    end

    logic [31:0] value [COUNTERS];
    always_comb begin
        rdata = 32'd0;
        for (int i = 0; i < COUNTERS; i++) rdata = rdata | value[i];
    end

    for (genvar k = 0; k < COUNTERS; k++) begin : g_counter
        logic [63:0] count;
        logic [3:0]  sel;
        logic        at_low, at_high, at_event;
        assign at_low   = num == 12'hB03 + 12'(k);
        assign at_high  = num == 12'hB83 + 12'(k);
        assign at_event = num == 12'h323 + 12'(k);
        assign value[k] = at_low ? count[31:0] : at_high ? count[63:32] : at_event ? {28'b0, sel} : 32'd0;
        always_ff @(posedge clk) begin
            if (rst)                sel <= 4'd0;
            else if (we && at_event) sel <= wdata[3:0];
            if (rst)                count <= 64'd0;
            else if (we && at_low)  count[31:0]  <= wdata;
            else if (we && at_high) count[63:32] <= wdata;
            else if (pulse[sel])    count <= count + 64'd1;
        end
    end
endmodule
