// 附录 A1 的全部例子：每个模块演示一种写法。
// `make check` 用 Verilator（lint）、Icarus Verilog（仿真）和 Yosys（综合）把它们都过一遍；
// `make cells` 列出每个模块被 Yosys 变成了哪些元件。

package cheat_pkg;
    typedef enum logic [1:0] {ADD, SUB, AND_, OR_} op_t;

    typedef struct packed {
        logic       valid;                      // 最先写的字段在最高位
        logic [3:0] tag;
        logic [7:0] data;
    } pkt_t;

    localparam int DATA_W = 8;                  // 常数也可以放在包里，大家共用
endpackage

// ───────────────────────── 模块、端口、参数、实例 ─────────────────────────
module ch_module #(
    parameter int W = 8                         // 参数：每次实例化时可以给不同的值
) (
    input  logic         clk,                   // 每个端口：方向、类型、位宽、名字
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) q <= d;
endmodule

module ch_instance (
    input  logic        clk,
    input  logic [15:0] d,
    output logic [15:0] q
);
    logic [15:0] mid;                           // 模块内部的连线

    ch_module #(.W(16)) u_a (.clk(clk), .d(d),   .q(mid));     // .端口名(接到哪根线)
    ch_module #(.W(16)) u_b (.clk(clk), .d(mid), .q(q));
endmodule

// ───────────────────────── 常数、拼接、切片 ─────────────────────────
module ch_bits (
    input  logic [7:0]  a,
    input  logic [3:0]  n,
    input  logic [1:0]  i,
    output logic [15:0] cat,
    output logic [15:0] rep,
    output logic [3:0]  hi,
    output logic [7:0]  sext,
    output logic [7:0]  zext,
    output logic [3:0]  nib
);
    logic [15:0] word;
    assign word = {a, 8'h5A};                   // 拼接：a 在高 8 位，常数 0x5A 在低 8 位

    assign cat  = word;
    assign rep  = {4{n}};                       // 复制：n 重复 4 次
    assign hi   = a[7:4];                       // 取固定的一段
    assign sext = {{4{n[3]}}, n};               // 符号扩展：把最高位复制上去
    assign zext = {4'b0, n};                    // 零扩展
    assign nib  = word[4*i +: 4];               // 取“从第 4*i 位起、宽 4 位”的一段，起点可以是变量
endmodule

// ───────────────────────── 运算 ─────────────────────────
module ch_ops (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic [2:0] sh,
    output logic [7:0] sum,
    output logic [7:0] band,
    output logic [7:0] shl,
    output logic [7:0] sra,
    output logic       eq,
    output logic       ltu,
    output logic       lts,
    output logic       any,
    output logic       both
);
    assign sum  = a + b;                        // 加法器（进位丢掉：结果只留 8 位）
    assign band = a & b;                        // 按位与：8 个与门
    assign shl  = a << sh;                      // 左移，移出去的丢掉，低位补 0
    assign sra  = $signed(a) >>> sh;            // 算术右移：高位补符号位
    assign eq   = (a == b);
    assign ltu  = (a < b);                      // 无符号比较
    assign lts  = ($signed(a) < $signed(b));    // 有符号比较
    assign any  = |a;                           // 缩减：a 的 8 位全部或在一起
    assign both = (a != 8'd0) && (b != 8'd0);   // 逻辑与：两边各先变成 1 位
endmodule

// ───────────────────────── 组合逻辑 ─────────────────────────
module ch_mux2 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic       sel,
    output logic [7:0] y
);
    assign y = sel ? b : a;
endmodule

module ch_case (
    input  cheat_pkg::op_t                 op,  // 包里的名字：包名::名字
    input  logic [cheat_pkg::DATA_W-1:0]   a,
    input  logic [cheat_pkg::DATA_W-1:0]   b,
    output logic [cheat_pkg::DATA_W-1:0]   y
);
    always_comb begin
        unique case (op)                        // unique：声明各分支互斥、且总有一支成立
            cheat_pkg::ADD:  y = a + b;
            cheat_pkg::SUB:  y = a - b;
            cheat_pkg::AND_: y = a & b;
            cheat_pkg::OR_:  y = a | b;
        endcase
    end
endmodule

module ch_casez (
    input  logic [3:0] req,
    output logic [1:0] idx,
    output logic       found
);
    always_comb begin
        idx   = 2'd0;                           // 先给默认值：下面没有覆盖到的情况就用它
        found = 1'b1;
        casez (req)                             // ? 表示“这一位不看”
            4'b???1: idx = 2'd0;
            4'b??10: idx = 2'd1;
            4'b?100: idx = 2'd2;
            4'b1000: idx = 2'd3;
            default: found = 1'b0;
        endcase
    end
endmodule

module ch_loop (
    input  logic [7:0] v,
    output logic [3:0] ones
);
    always_comb begin
        ones = '0;
        for (int k = 0; k < 8; k++)             // 循环在综合时被展开：这里是 8 个加法器串起来
            ones = ones + {3'b0, v[k]};
    end
endmodule

// ───────────────────────── 时序逻辑 ─────────────────────────
module ch_dff (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk) q <= d;            // 时钟上升沿把 d 存进 q
endmodule

module ch_dff_rst_en (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= '0;                   // 同步复位：只在时钟沿生效
        else if (en) q <= d;                    // 使能：en 为 0 时保持原值
    end
endmodule

module ch_dff_arst (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) q <= '0;                    // 异步复位：rst_n 一拉低立刻清零，不等时钟
        else        q <= d;
    end
endmodule

module ch_counter #(
    parameter  int MAX = 9,
    localparam int W   = $clog2(MAX + 1)        // 由别的参数算出来的量；$clog2：装下这个数要几位
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] cnt,
    output logic         wrap
);
    assign wrap = en && (cnt == W'(MAX));

    always_ff @(posedge clk) begin
        if (rst)       cnt <= '0;
        else if (wrap) cnt <= '0;
        else if (en)   cnt <= cnt + 1'b1;
    end
endmodule

module ch_shiftreg (
    input  logic       clk,
    input  logic       din,
    output logic [3:0] taps
);
    always_ff @(posedge clk)
        taps <= {taps[2:0], din};               // 右边用的全是时钟沿之前的旧值
endmodule

// ───────────────────────── 状态机 ─────────────────────────
module ch_fsm (
    input  logic clk,
    input  logic rst,
    input  logic go,
    input  logic last,
    output logic busy,
    output logic done
);
    typedef enum logic [1:0] {IDLE, RUN, DONE} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin              // 第一段：状态寄存器
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin                           // 第二段：算下一个状态
        next = state;
        case (state)
            IDLE:    if (go)   next = RUN;
            RUN:     if (last) next = DONE;
            DONE:    next = IDLE;
            default: next = IDLE;
        endcase
    end

    assign busy = (state == RUN);               // 输出只由当前状态决定
    assign done = (state == DONE);
endmodule

// ───────────────────────── 存储器 ─────────────────────────
module ch_ram_sync #(
    parameter int AW = 8,
    parameter int DW = 8
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] addr,
    input  logic [DW-1:0] wdata,
    output logic [DW-1:0] rdata
);
    logic [DW-1:0] mem [2**AW];                 // 2**AW 个字，每个 DW 位

    always_ff @(posedge clk) begin
        if (we) mem[addr] <= wdata;
        rdata <= mem[addr];                     // 同步读：数据下一拍才出来 → 能用 FPGA 的块 RAM
    end
endmodule

module ch_regfile (
    input  logic       clk,
    input  logic       we,
    input  logic [2:0] waddr,
    input  logic [7:0] wdata,
    input  logic [2:0] raddr,
    output logic [7:0] rdata
);
    logic [7:0] regs [8];

    always_ff @(posedge clk)
        if (we) regs[waddr] <= wdata;

    assign rdata = regs[raddr];                 // 异步读：地址一变数据就跟着变 → 触发器或分布式 RAM
endmodule

// ───────────────────────── generate、函数、结构体 ─────────────────────────
module ch_generate #(
    parameter int N = 4
) (
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    input  logic         cin,
    output logic [N-1:0] s,
    output logic         cout
);
    logic [N:0] c;
    assign c[0] = cin;

    for (genvar i = 0; i < N; i++) begin : g_fa // 生成 N 份同样的电路，第 i 份叫 g_fa[i]
        assign s[i]     = a[i] ^ b[i] ^ c[i];
        assign c[i + 1] = (a[i] & b[i]) | (c[i] & (a[i] ^ b[i]));
    end

    assign cout = c[N];
endmodule

module ch_function (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] big
);
    function automatic logic [7:0] max2(input logic [7:0] x, input logic [7:0] y);
        max2 = (x > y) ? x : y;                 // 给函数名赋值，就是返回值
    endfunction

    assign big = max2(a, b);                    // 调用一次，就多出一份这样的电路
endmodule

module ch_struct (
    input  cheat_pkg::pkt_t in,
    output cheat_pkg::pkt_t out,
    output logic [7:0]      data
);
    assign data = in.valid ? in.data : 8'h00;   // 用名字取字段

    always_comb begin
        out     = in;                           // 整个结构体一起传
        out.tag = in.tag + 4'd1;                // 再单独改其中一个字段
    end
endmodule
