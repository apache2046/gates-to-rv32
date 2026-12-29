// 控制与状态寄存器，端口和行为与 cpu/trap/csr.sv 完全相同，改的只有电路的样子：
//   · 每个 32 位的寄存器一个时钟门控，不写的时候时钟不来
//   · 写进去的数只有一条总线 wr，复位和进 trap 的时候它自己就是 0：两根控制线管住 32 位，不用每一位再与一次
//   · mepc、mcause、mtval 存的是反码：“总线或上 trap 送来的数”再取反，正好是一个 a21oi，存原码还要多一个反相器
//   · 两个 64 位计数器切成几段，低位没有进位时，高段的时钟停着
module csr #(
    parameter logic [31:0] MISA = 32'h4000_0100
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [11:0] addr,
    input  logic [1:0]  op,
    input  logic        wen,
    input  logic [31:0] src,
    input  logic        commit,
    output logic [31:0] rdata,
    output logic        bad,
    input  logic        trap,
    /* verilator lint_off UNUSEDSIGNAL */
    input  logic [31:0] trap_pc,        // 最低两位永远是 0，不存
    /* verilator lint_on UNUSEDSIGNAL */
    input  logic [31:0] trap_cause,
    input  logic [31:0] trap_tval,
    input  logic        mret,
    output logic [31:0] trap_target,
    output logic [31:0] mepc,
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    output logic        irq_pending,
    output logic [31:0] irq_cause,
    input  logic        retired,
    input  logic [63:0] mtime
);
    logic        st_mie, st_mpie, msie, mtie, meie;
    logic [31:0] mscratch, mcause, mtval;
    logic [31:0] cause_n, tval_n;                       // 存的是反码
    logic [31:2] tvec, epc, epc_n;
    logic        tvec0;
    logic [63:0] mcycle, minstret;

    logic [31:0] mstatus, mie, mip, mtvec;
    assign mstatus = {19'b0, 2'b11, 3'b0, st_mpie, 3'b0, st_mie, 3'b0};
    assign mie     = {20'b0, meie, 3'b0, mtie, 3'b0, msie, 3'b0};
    assign mip     = {20'b0, irq_external, 3'b0, irq_timer, 3'b0, irq_software, 3'b0};
    assign mtvec   = {tvec, 1'b0, tvec0};
    assign mepc    = {epc, 2'b00};
    assign epc     = ~epc_n;
    assign mcause  = ~cause_n;
    assign mtval   = ~tval_n;

    // ───────────────────────── 读：每个编号一根选择线，与完再或 ─────────────────────────
    logic s300, s301, s304, s305, s340, s341, s342, s343, s344, scl, sch, sil, sih, stl, sth, zero;
    logic cnt;                                          // 0xB__ 和 0xC__ 里的计数器：低 8 位说是哪一个
    assign cnt  = addr[11:8] == 4'hB || addr[11:8] == 4'hC;
    assign s300 = addr == 12'h300;
    assign s301 = addr == 12'h301;
    assign s304 = addr == 12'h304;
    assign s305 = addr == 12'h305;
    assign s340 = addr == 12'h340;
    assign s341 = addr == 12'h341;
    assign s342 = addr == 12'h342;
    assign s343 = addr == 12'h343;
    assign s344 = addr == 12'h344;
    assign scl  = cnt && addr[7:0] == 8'h00;
    assign sch  = cnt && addr[7:0] == 8'h80;
    assign sil  = cnt && addr[7:0] == 8'h02;
    assign sih  = cnt && addr[7:0] == 8'h82;
    assign stl  = addr == 12'hC01;
    assign sth  = addr == 12'hC81;
    // 存在但恒为 0 的：性能计数器三组，和几个只读的编号
    assign zero = ((addr[11:5] == 7'b1011_000 || addr[11:5] == 7'b1011_100 || addr[11:5] == 7'b0011_001)
                   && addr[4:0] >= 5'd3)
                  || addr == 12'h310 || (addr[11:3] == 9'b1111_0001_0 && addr[2:0] >= 3'd1 && addr[2:0] <= 3'd5);

    assign rdata = ({32{s300}} & mstatus)          | ({32{s301}} & MISA)           | ({32{s304}} & mie)
                 | ({32{s305}} & mtvec)            | ({32{s340}} & mscratch)       | ({32{s341}} & mepc)
                 | ({32{s342}} & mcause)           | ({32{s343}} & mtval)          | ({32{s344}} & mip)
                 | ({32{scl}}  & mcycle[31:0])     | ({32{sch}}  & mcycle[63:32])
                 | ({32{sil}}  & minstret[31:0])   | ({32{sih}}  & minstret[63:32])
                 | ({32{stl}}  & mtime[31:0])      | ({32{sth}}  & mtime[63:32]);
    assign bad   = !(s300 || s301 || s304 || s305 || s340 || s341 || s342 || s343 || s344
                     || scl || sch || sil || sih || stl || sth || zero)
                   || (wen && addr[11:10] == 2'b11);

    // ───────────────────────── 中断，和 trap 的入口 ─────────────────────────
    assign irq_pending = st_mie && ((irq_external && meie) || (irq_software && msie) || (irq_timer && mtie));
    assign irq_cause   = (irq_external && meie) ? 32'h8000_000B :
                         (irq_software && msie) ? 32'h8000_0003 : 32'h8000_0007;
    logic by_number;
    assign by_number   = tvec0 && trap_cause[31];
    assign trap_target = {tvec + (by_number ? {25'b0, trap_cause[4:0]} : 30'd0), 2'b00};

    // ───────────────────────── 写 ─────────────────────────
    logic        w, use_old, use_src, clr;
    logic [31:0] wr;                                    // 要写的数；复位和 trap 的时候是 0
    assign w       = commit && wen;
    assign use_old = op != 2'b01 && !rst && !trap;      // csrrs、csrrc 要用旧值
    assign use_src = op != 2'b11 && !rst && !trap;      // csrrw、csrrs 要用 src 里的 1
    assign clr     = op == 2'b11;                       // csrrc：src 里是 1 的位清掉
    assign wr      = (src & {32{use_src}}) | (rdata & {32{use_old}} & ~(src & {32{clr}}));

    always_ff @(posedge clk) begin
        if (rst) begin
            st_mie  <= 1'b0;
            st_mpie <= 1'b0;
            {meie, mtie, msie} <= 3'b000;
        end else begin
            if (trap)            {st_mpie, st_mie} <= {st_mie, 1'b0};
            else if (mret)       {st_mpie, st_mie} <= {1'b1, st_mpie};
            else if (w && s300)  {st_mpie, st_mie} <= {wr[7], wr[3]};
            if (w && s304)       {meie, mtie, msie} <= {wr[11], wr[7], wr[3]};
        end
    end

    gated_reg #(31) u_tvec    (.clk, .en (rst || (w && s305)), .d ({wr[31:2], wr[0]}), .q ({tvec, tvec0}));
    gated_reg #(32) u_scratch (.clk, .en (rst || (w && s340)), .d (wr),                .q (mscratch));

    // 进 trap 时这三个记的是别的数，那时 wr 是 0；平时 t 是 0
    logic t;
    assign t = trap && !rst;
    gated_reg #(30) u_epc   (.clk, .en (rst || trap || (w && s341)), .q (epc_n),   .d (~(({30{t}} & trap_pc[31:2]) | wr[31:2])));
    gated_reg #(32) u_cause (.clk, .en (rst || trap || (w && s342)), .q (cause_n), .d (~(({32{t}} & trap_cause) | wr)));
    gated_reg #(32) u_tval  (.clk, .en (rst || trap || (w && s343)), .q (tval_n),  .d (~(({32{t}} & trap_tval) | wr)));

    // 写计数器的编号只有 0xB__ 这一组；0xC__ 是只读的，写它会报非法，走不到这里
    csr_counter u_cycle   (.clk, .rst, .inc (1'b1),    .wr_lo (w && scl), .wr_hi (w && sch), .wr, .q (mcycle));
    csr_counter u_instret (.clk, .rst, .inc (retired), .wr_lo (w && sil), .wr_hi (w && sih), .wr, .q (minstret));
endmodule

// 64 位计数器，可以分两半写。切成五段，每段只有在低段全是 1、真的要进位时才收到时钟。
// 写一半的那个周期不加 1，另一半保持不动，和 cpu/trap/csr.sv 一样。
module csr_counter (
    input  logic        clk,
    input  logic        rst,
    input  logic        inc,
    input  logic        wr_lo,
    input  logic        wr_hi,
    input  logic [31:0] wr,
    output logic [63:0] q
);
    logic up, l_lo, l_hi;                               // up：这个周期加 1；l_：从 wr 装进来（复位也算）
    assign l_lo = rst || wr_lo;
    assign l_hi = rst || wr_hi;
    assign up   = inc && !wr_lo && !wr_hi && !rst;

    logic [31:0] wx;                                    // 双数位取反，原因见 count_seg.sv
    logic        c4, c12, c20, c32;                     // 进到这一段来的进位
    logic        fa, fb, fc, fd;                        // 这一段全是 1
    /* verilator lint_off UNUSEDSIGNAL */
    logic        fe;
    /* verilator lint_on UNUSEDSIGNAL */
    assign wx  = wr ^ 32'h5555_5555;
    assign c4  = up  && fa;
    assign c12 = c4  && fb;
    assign c20 = c12 && fc;
    assign c32 = c20 && fd;

    count_seg #(4)  u_a (.clk, .en (l_lo || up),  .load (l_lo), .dx (wx[3:0]),   .q (q[3:0]),   .full (fa));
    count_seg #(8)  u_b (.clk, .en (l_lo || c4),  .load (l_lo), .dx (wx[11:4]),  .q (q[11:4]),  .full (fb));
    count_seg #(8)  u_c (.clk, .en (l_lo || c12), .load (l_lo), .dx (wx[19:12]), .q (q[19:12]), .full (fc));
    count_seg #(12) u_d (.clk, .en (l_lo || c20), .load (l_lo), .dx (wx[31:20]), .q (q[31:20]), .full (fd));
    count_seg #(32) u_e (.clk, .en (l_hi || c32), .load (l_hi), .dx (wx),        .q (q[63:32]), .full (fe));
endmodule
