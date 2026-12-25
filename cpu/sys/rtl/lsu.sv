// 访存单元（load / store unit），在 M 段工作。它把一条访存指令变成对 dcache 的一两次“按字”访问：
//   load   读一次，再挑出要的字节、做符号扩展
//   store  写一次，数据放到对应的字节位置，用 strb 说明写哪几个字节
//   lr     读一次，同时记下“预约”
//   sc     预约还在就写一次；不在了也照样读一次（丢掉结果），好让坏地址同样报错
//   amo*   先读一次，算出新值，再写一次。两次之间指令一直占着 M 段，中断插不进来，
//          单核上这就是“原子”。别的主设备（DMA）不受此约束，所以锁变量不要交给 DMA 去改
module lsu #(
    parameter int DC_BYTES      = 4096,
    parameter int DC_WAYS       = 2,
    parameter int DC_LINE_BYTES = 16,
    parameter bit DC_WRITEBACK  = 1'b1,
    parameter int DC_WBUF       = 4
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [31:0] x_addr,                 // X 段算出的地址：让 RAM 提前一个周期开始查
    // M 段的指令。active 保持到 done 为止
    input  logic        active,                 // 是一条要执行的访存指令
    input  logic        load,
    input  logic        store,
    input  logic        atomic,
    input  logic [2:0]  funct3,
    input  logic [4:0]  funct5,                 // 原子操作的种类
    input  logic [31:0] addr,
    input  logic [31:0] wdata,                  // rs2
    output logic        done,
    output logic        way_match,              // 见 dcache.sv：done = done_if[way_match]
    output logic [1:0]  done_if,
    output logic        fault,                  // 和 done 一起：引发异常，什么都没有改变
    output logic [3:0]  cause,
    output logic [31:0] result,                 // 写回 rd 的值
    input  logic        drop_resv,              // 进入 trap：预约作废
    // 退休记录要的：读写了哪几个字节，各是什么
    output logic [3:0]  log_rmask,
    output logic [3:0]  log_wmask,
    output logic [31:0] log_rdata,
    output logic [31:0] log_wdata,
    // fence.i
    input  logic        flush,
    output logic        flush_done,
    // 数据总线
    output logic        a_valid,
    input  logic        a_ready,
    output logic [31:0] a_addr,
    output logic        a_write,
    output logic [7:0]  a_len,
    output logic        w_valid,
    input  logic        w_ready,
    output logic [31:0] w_data,
    output logic [3:0]  w_strb,
    output logic        w_last,
    input  logic        r_valid,
    output logic        r_ready,
    input  logic [31:0] r_data,
    input  logic        r_err,
    input  logic        r_last,
    output logic        ev_access,
    output logic        ev_miss,
    output logic        ev_writeback
);
    localparam logic [4:0] LR = 5'b00010;
    localparam logic [4:0] SC = 5'b00011;

    // ── 当场就能判断的异常：地址没对齐；对设备区做原子操作 ──
    logic misaligned, forbidden, is_lr, is_sc, is_amo;
    assign misaligned = (funct3[1:0] == 2'b01 && addr[0])
                        || (funct3[1:0] == 2'b10 && addr[1:0] != 2'b00);
    assign forbidden  = atomic && !addr[31];
    assign is_lr      = atomic && funct5 == LR;
    assign is_sc      = atomic && funct5 == SC;
    assign is_amo     = atomic && !is_lr && !is_sc;

    // ── 预约：一个字的地址 ──
    logic        resv_valid, sc_ok;
    logic [31:2] resv_addr;
    assign sc_ok = resv_valid && resv_addr == addr[31:2];

    // ── amo 的两步 ──
    logic        second;                        // 正在做第二步：写
    logic [31:0] old_word;                      // 第一步读到的旧值
    logic        mem_req, mem_we, mem_done, mem_err;
    logic [1:0]  mem_done_if;
    logic [31:0] mem_rdata, mem_wdata;
    logic [3:0]  mem_strb;
    assign mem_req = active && !misaligned && !forbidden;
    assign mem_we  = store || (is_sc && sc_ok) || (is_amo && second);

    always_ff @(posedge clk) begin
        if (rst) begin
            second     <= 1'b0;
            resv_valid <= 1'b0;
        end else begin
            if (mem_req && mem_done) second <= is_amo && !second && !mem_err;
            if (drop_resv || (active && done && is_sc)) resv_valid <= 1'b0;
            else if (active && done && is_lr)           resv_valid <= 1'b1;
        end
        if (is_lr) resv_addr <= addr[31:2];
        if (!second) old_word <= mem_rdata;
    end

    // ── amo 的运算 ──
    logic [31:0] amo_new;
    logic        less, take_old;
    assign less     = (old_word[31] == wdata[31]) ? (old_word < wdata)
                                                  : (old_word[31] != funct5[3]);
    assign take_old = less != funct5[2];        // min 要小的，max 要大的；funct5[3] = 1 是无符号
    always_comb begin
        case (funct5)
            5'b00000: amo_new = old_word + wdata;
            5'b00100: amo_new = old_word ^ wdata;
            5'b01100: amo_new = old_word & wdata;
            5'b01000: amo_new = old_word | wdata;
            5'b00001: amo_new = wdata;          // swap
            default:  amo_new = take_old ? old_word : wdata;
        endcase
    end

    // ── 写：把数据复制到每个字节位置，strb 决定真正写哪几个 ──
    always_comb begin
        case (funct3[1:0])
            2'b00:   begin mem_wdata = {4{wdata[7:0]}};  mem_strb = 4'b0001 << addr[1:0]; end
            2'b01:   begin mem_wdata = {2{wdata[15:0]}}; mem_strb = 4'b0011 << addr[1:0]; end
            default: begin mem_wdata = is_amo ? amo_new : wdata; mem_strb = 4'b1111; end
        endcase
    end

    dcache #(
        .BYTES(DC_BYTES), .WAYS(DC_WAYS), .LINE_BYTES(DC_LINE_BYTES), .WRITEBACK(DC_WRITEBACK),
        .WBUF(DC_WBUF)
    ) u_dcache (
        .clk, .rst, .x_addr, .req (mem_req), .we (mem_we), .addr, .wdata (mem_wdata),
        .strb (mem_strb), .stay (active && !done), .done (mem_done), .way_match,
        .done_if (mem_done_if), .err (mem_err), .rdata (mem_rdata), .flush, .flush_done,
        .a_valid, .a_ready, .a_addr, .a_write, .a_len, .w_valid, .w_ready, .w_data, .w_strb,
        .w_last, .r_valid, .r_ready, .r_data, .r_err, .r_last,
        .ev_access, .ev_miss, .ev_writeback
    );

    // ── 结果 ──
    assign fault = misaligned || forbidden || mem_err;
    assign done_if = {2{misaligned || forbidden}}
                     | (mem_done_if & {2{!is_amo || second || mem_err}});
    assign done    = done_if[way_match];
    always_comb
        if (load || is_lr) cause = misaligned ? sys_pkg::EXC_LOAD_ALIGN  : sys_pkg::EXC_LOAD_FAULT;
        else               cause = misaligned ? sys_pkg::EXC_STORE_ALIGN : sys_pkg::EXC_STORE_FAULT;

    logic [31:0] shifted;
    assign shifted = mem_rdata >> {addr[1:0], 3'b000};
    always_comb begin
        case (funct3)
            3'b000:  result = {{24{shifted[7]}}, shifted[7:0]};                 // lb
            3'b001:  result = {{16{shifted[15]}}, shifted[15:0]};               // lh
            3'b100:  result = {24'b0, shifted[7:0]};                            // lbu
            3'b101:  result = {16'b0, shifted[15:0]};                           // lhu
            default: result = is_sc ? {31'b0, !sc_ok} : is_amo ? old_word : mem_rdata;
        endcase
    end

    // ── 退休记录 ──
    logic [3:0]  size_mask;
    logic [31:0] size_bits;
    assign size_mask = (funct3[1:0] == 2'b00) ? 4'b0001
                       : (funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size_mask[3]}}, {8{size_mask[2]}}, {8{size_mask[1]}}, {8{size_mask[0]}}};
    assign log_rmask = (load || is_lr || is_amo) ? size_mask : 4'b0000;
    assign log_wmask = (store || is_amo || (is_sc && sc_ok)) ? size_mask : 4'b0000;
    assign log_rdata = is_amo ? old_word : shifted & size_bits;
    assign log_wdata = is_amo ? amo_new : wdata & size_bits;
endmodule
