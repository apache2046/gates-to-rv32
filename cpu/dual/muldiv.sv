// 乘除部件，跟着 EX、MEM 两段走。
//   乘：四个小乘积在 EX 段末尾存进寄存器，MEM 段把它们加起来，所以结果和取数一样，在 MEM 段末尾才有；
//   除：在 EX 段一位一位地试商，算完之前 busy 一直是 1，整条流水线等它（一次除法在 EX 段停 34 个周期）
module muldiv (
    input  logic        clk,
    input  logic        rst,           // 复位，也用来作废正在算的除法
    input  logic        valid,         // EX 段里有一条乘除指令
    input  logic        go,            // MEM 段空得出来，算完就可以往前走
    input  logic [2:0]  funct3,
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        busy,          // 还没算完
    output logic [31:0] result         // 这条指令走到 MEM 段时，这里就是它的结果
);
    logic is_div;
    assign is_div = valid && funct3[2];

    // ───────────────────────── 乘 ─────────────────────────
    // 每个操作数切成高低两半，高的一半补一位符号：mulh 两个都有符号，mulhsu 只有 a 有
    logic               a_sign, b_sign;
    logic signed [16:0] ah, al, bh, bl;
    assign a_sign = (funct3[1:0] == 2'b01 || funct3[1:0] == 2'b10) && a[31];
    assign b_sign = (funct3[1:0] == 2'b01) && b[31];
    assign ah = {a_sign, a[31:16]};
    assign al = {1'b0,   a[15:0]};
    assign bh = {b_sign, b[31:16]};
    assign bl = {1'b0,   b[15:0]};

    logic signed [31:0] hh, ll;                     // 高 × 高、低 × 低
    logic signed [33:0] hl, lh;                     // 交叉的两个，有正有负
    always_ff @(posedge clk) begin
        if (go) begin
            hh <= ah * bh;
            hl <= ah * bl;
            lh <= al * bh;
            ll <= al * bl;
        end
    end

    logic [47:0] mid;
    logic [63:0] product;
    assign mid     = {{14{hl[33]}}, hl} + {{14{lh[33]}}, lh};
    assign product = {hh, ll} + {mid, 16'b0};

    // ───────────────────────── 除 ─────────────────────────
    // 先取绝对值，除完再补符号。除以 0 不用另外判断：每一位都“够减”，商自然是全 1，余数就是被除数
    logic [5:0]  step;                              // 0 空闲，1 – 32 正在算，33 算完了
    logic [31:0] quot, rem, divisor;
    logic        neg_q, neg_r;
    logic [32:0] trial;                             // 余数左移一位、补上被除数的下一位，再减去除数

    assign busy  = is_div && step != 6'd33;
    assign trial = {rem, quot[31]} - {1'b0, divisor};

    always_ff @(posedge clk) begin
        if (rst)                step <= 6'd0;
        else if (step == 6'd0)  step <= is_div ? 6'd1 : 6'd0;
        else if (step != 6'd33) step <= step + 6'd1;
        else if (go)            step <= 6'd0;
    end
    always_ff @(posedge clk) begin
        if (step == 6'd0) begin
            quot    <= (!funct3[0] && a[31]) ? -a : a;               // funct3 最低位是 1 的是无符号除法
            divisor <= (!funct3[0] && b[31]) ? -b : b;
            rem     <= 32'd0;
            neg_q   <= !funct3[0] && (a[31] != b[31]) && b != 32'd0;
            neg_r   <= !funct3[0] && a[31];
        end else if (step != 6'd33) begin
            rem  <= trial[32] ? {rem[30:0], quot[31]} : trial[31:0];    // 不够减就保留原来的
            quot <= {quot[30:0], !trial[32]};
        end
    end

    // ───────────────────────── 走进 MEM 段 ─────────────────────────
    logic [2:0]  op_m;
    logic [31:0] div_m;
    always_ff @(posedge clk) begin
        if (go) begin
            op_m  <= funct3;
            div_m <= funct3[1] ? (neg_r ? -rem : rem) : (neg_q ? -quot : quot);
        end
    end
    assign result = op_m[2] ? div_m : (op_m[1:0] == 2'b00) ? product[31:0] : product[63:32];
endmodule
