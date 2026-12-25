// reservation station：指令等操作数的地方。
// 每一格是一条指令和它的两个操作数。操作数要么已经是值，要么记着“等 ROB 的第几项”。每个周期把所有的结果总线看一遍，
// 等的正好是它，就把值抄下来。两个操作数都齐了的就可以走，和程序里的先后无关：乱序就发生在这里
module rs #(
    parameter int N       = 8,                    // 几格
    parameter int PICKS   = 2,                    // 一个周期最多送走几条
    parameter int BUSES   = 4,                    // 几条结果总线
    parameter int ROB     = 16,                   // ROB 有几项（算先后要用）
    parameter bit INORDER = 1'b0,                 // 1：只看最老的一条（除法一算几十个周期，中途不能换人）
    parameter int W       = 8                     // 一条指令多少位
) (
    input  logic                    clk,
    input  logic                    rst,          // 复位，也用来全部作废
    input  logic [5:0]              head,         // ROB 里最老的一项，离它越近越老
    // 放进来，最多两条。操作数 0、1 属于第一条，2、3 属于第二条
    input  logic [1:0]              put,
    input  logic [1:0][W-1:0]       in_x,
    input  logic [1:0][5:0]         in_id,
    input  logic [3:0]              in_rdy,
    input  logic [3:0][5:0]         in_tag,
    input  logic [3:0][31:0]        in_val,
    output logic [1:0]              free,         // 空着几格，两格以上都报 2
    // 结果总线：谁算完了，值是多少
    input  logic [BUSES-1:0]        cdb_v,
    input  logic [BUSES-1:0][5:0]   cdb_id,
    input  logic [BUSES-1:0][31:0]  cdb_val,
    // 送走
    input  logic                    accept,       // 部件这个周期收不收
    output logic [PICKS-1:0]        go,
    output logic [PICKS-1:0][W-1:0] out_x,
    output logic [PICKS-1:0][5:0]   out_id,
    output logic [PICKS-1:0][31:0]  out_a,
    output logic [PICKS-1:0][31:0]  out_b
);
    localparam int IW = (N > 1) ? $clog2(N) : 1;

    logic [N-1:0]        v, ra, rb;               // 这一格有指令；两个操作数各自到了没有
    logic [N-1:0][W-1:0] x;
    logic [N-1:0][5:0]   id, ta, tb;              // 它自己是 ROB 的第几项；两个操作数各在等第几项
    logic [N-1:0][31:0]  a, b;

    // ── 挑：齐了的里面，最老的先走 ──
    logic [N-1:0]             leave;
    logic [PICKS-1:0][IW-1:0] pick;
    logic [5:0]               age, best;
    always_comb begin
        leave = '0;
        go    = '0;
        pick  = '0;
        age   = '0;
        best  = '0;
        for (int p = 0; p < PICKS; p++) begin
            for (int i = 0; i < N; i++) begin
                age = (id[i] - head) & 6'(ROB - 1);
                if (v[i] && !leave[i] && (INORDER || (ra[i] && rb[i])) && (!go[p] || (INORDER ? age < best : age > best))) begin
                    go[p]   = 1'b1;
                    pick[p] = IW'(i);
                    best    = age;
                end
            end
            if (!(ra[pick[p]] && rb[pick[p]])) go[p] = 1'b0;
            if (go[p]) leave[pick[p]] = 1'b1;
            out_x[p]  = x[pick[p]];
            out_id[p] = id[pick[p]];
            out_a[p]  = a[pick[p]];
            out_b[p]  = b[pick[p]];
        end
    end

    // ── 找两个空格 ──
    logic [IW-1:0] s0, s1, second;
    always_comb begin
        free = 2'd0;
        s0   = '0;
        s1   = '0;
        for (int i = 0; i < N; i++)
            if (!v[i] && free != 2'd2) begin
                if (free == 2'd0) s0 = IW'(i);
                else              s1 = IW'(i);
                free = free + 2'd1;
            end
    end
    assign second = put[0] ? s1 : s0;

    always_ff @(posedge clk) begin
        if (rst) begin
            v <= '0;
        end else begin
            for (int p = 0; p < PICKS; p++)
                if (go[p] && accept) v[pick[p]] <= 1'b0;
            if (put[0]) v[s0]     <= 1'b1;
            if (put[1]) v[second] <= 1'b1;
        end
    end

    always_ff @(posedge clk) begin
        // 听总线：等的正好是它，把值抄下来
        for (int i = 0; i < N; i++)
            for (int k = 0; k < BUSES; k++) begin
                if (cdb_v[k] && !ra[i] && ta[i] == cdb_id[k]) begin
                    ra[i] <= 1'b1;
                    a[i]  <= cdb_val[k];
                end
                if (cdb_v[k] && !rb[i] && tb[i] == cdb_id[k]) begin
                    rb[i] <= 1'b1;
                    b[i]  <= cdb_val[k];
                end
            end
        if (put[0]) begin
            x[s0]  <= in_x[0];
            id[s0] <= in_id[0];
            ra[s0] <= in_rdy[0];
            ta[s0] <= in_tag[0];
            a[s0]  <= in_val[0];
            rb[s0] <= in_rdy[1];
            tb[s0] <= in_tag[1];
            b[s0]  <= in_val[1];
        end
        if (put[1]) begin
            x[second]  <= in_x[1];
            id[second] <= in_id[1];
            ra[second] <= in_rdy[2];
            ta[second] <= in_tag[2];
            a[second]  <= in_val[2];
            rb[second] <= in_rdy[3];
            tb[second] <= in_tag[3];
            b[second]  <= in_val[3];
        end
    end
endmodule
