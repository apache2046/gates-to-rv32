// 调试传输模块（DTM）：JTAG 扫描进来的位，在这里变成对 Debug Module 的一次读或写。照 RISC-V 调试规范 1.0 的 6.1 节。
//   四个数据寄存器合用一条 41 位的移位寄存器，低位先出：
//     ir = 01  IDCODE  32 位  这是什么芯片
//     ir = 10  dtmcs   32 位  DTM 自己的情况：地址有几位、上一次出错没有
//     ir = 11  dmi     41 位  {地址 7 位，数据 32 位，操作 2 位}
//     其他     BYPASS   1 位  不关我的事，让位流快点过去
module jtag_dtm #(
    parameter logic [31:0] IDCODE = 32'h1003_2001      // 版本 1，型号 0032，厂商 0（没有分给任何人），最低位固定是 1
) (
    input  logic        tck,
    input  logic        tms,
    input  logic        tdi,
    output logic        tdo,
    // 给 dmi_cdc.sv
    output logic        start,
    output logic        write,
    output logic [6:0]  addr,
    output logic [31:0] wdata,
    input  logic        busy,
    input  logic [6:0]  last_addr,
    input  logic [31:0] rdata
);
    localparam logic [4:0] IR_IDCODE = 5'h01, IR_DTMCS = 5'h10, IR_DMI = 5'h11;
    localparam logic [1:0] OK = 2'd0, TOO_EARLY = 2'd3;

    logic [4:0]  ir;
    logic        reset, capture, shift, update;
    logic [40:0] dr;
    jtag_tap u_tap (.tck, .tms, .tdi, .tdo, .ir, .reset, .capture, .shift, .update, .dr_out(dr[0]));

    // ── 移位寄存器 ──
    logic [1:0]  stat;                      // 上一次的下场。TOO_EARLY 会粘住，直到调试器写 dmireset
    logic [1:0]  stat_now;
    logic [31:0] dtmcs;
    assign stat_now = busy ? TOO_EARLY : stat;
    assign dtmcs    = {17'd0, 3'd2, stat, 6'd7, 4'd1};  // 建议两趟之间在 RUN_TEST_IDLE 里多待一个 tck；地址 7 位；版本 1
    always_ff @(posedge tck) begin
        if (capture) begin
            case (ir)
                IR_IDCODE: dr <= {9'd0, IDCODE};
                IR_DTMCS:  dr <= {9'd0, dtmcs};
                IR_DMI:    dr <= {last_addr, busy ? 32'd0 : rdata, stat_now};   // 上一次的结果；还没做完就不看 rdata，它正在变
                default:   dr <= 41'd0;
            endcase
        end else if (shift) begin
            case (ir)                                                   // 新的一位从最高位进，最高位在哪里各不相同
                IR_IDCODE, IR_DTMCS: dr <= {9'd0, tdi, dr[31:1]};
                IR_DMI:              dr <= {tdi, dr[40:1]};
                default:             dr <= {40'd0, tdi};
            endcase
        end
    end

    // ── 收下 ──  调试器常常一口气发出几十趟扫描，最后才看结果。中间要是有一趟来早了，后面的必须全部作废，
    //            不能漏掉一次写、又接着做下一次。所以 TOO_EARLY 要粘住
    always_ff @(posedge tck) begin
        if (reset)                                                  stat <= OK;
        else if (capture && ir == IR_DMI)                           stat <= stat_now;
        else if (update && ir == IR_DTMCS && (dr[16] || dr[17]))    stat <= OK;     // dmireset、dtmhardreset
    end
    assign start = update && ir == IR_DMI && stat == OK && (dr[1:0] == 2'd1 || dr[1:0] == 2'd2);
    assign write = dr[1:0] == 2'd2;
    assign wdata = dr[33:2];
    assign addr  = dr[40:34];
endmodule
