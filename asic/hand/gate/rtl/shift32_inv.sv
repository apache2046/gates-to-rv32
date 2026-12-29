// 一个右移器，左移靠首尾颠倒；结构和手工网表一样，但只点名六只反相器，其余的单元让工具挑。
//
// 每一级都是反相的二选一 ~((d0 | s) & (d1 | sn))。如果写 sn = ~s，工具一眼看出这是普通的选择器，会改用别的单元去拼；
// sn 由一个指名的库单元给出，工具不往单元里面看，不知道两根线互补，只好照着式子做，正好是 o22ai_1。
module shift32 #(parameter bit SMALL_FIRST = 0) (        // 0：先移 16 位；1：先移 1 位
    input  logic [31:0] a,
    input  logic [4:0]  sh,
    input  logic        left, arith,
    output logic [31:0] y
);
    logic [4:0] sn;
    logic       left_n;
    genvar      k, i;
    generate
        for (k = 0; k < 5; k = k + 1) begin : g_sn
            sky130_fd_sc_hd__inv_2 u_inv (.A(sh[k]), .Y(sn[k]));
        end
    endgenerate
    sky130_fd_sc_hd__inv_2 u_left (.A(left), .Y(left_n));

    // v[0] 是输入，v[1] 颠倒过一次，v[2] 到 v[6] 依次右移 16、8、4、2、1 位（或者倒过来），v[7] 再颠倒一次。奇数级低有效
    wire [31:0] v [0:7];
    wire        fill = arith && a[31] && !left;
    assign v[0] = a;
    generate
        for (i = 0; i < 32; i = i + 1) begin : g_bit
            assign v[1][i] = ~((v[0][i] | left) & (v[0][31 - i] | left_n));
            assign v[7][i] = ~((v[6][i] | left) & (v[6][31 - i] | left_n));
        end
        for (k = 0; k < 5; k = k + 1) begin : g_stage
            localparam int S = SMALL_FIRST ? k : 4 - k;       // 这一级看移位量的第几位
            localparam int D = 1 << S;                        // 移几位
            wire f = k % 2 == 0 ? !fill : fill;               // 补进来的位跟着这一级的极性
            for (i = 0; i < 32; i = i + 1) begin : g_bit
                if (i + D < 32) begin : g_in
                    assign v[k + 2][i] = ~((v[k + 1][i] | sh[S]) & (v[k + 1][i + D] | sn[S]));
                end else begin : g_fill
                    assign v[k + 2][i] = ~((v[k + 1][i] | sh[S]) & (f | sn[S]));
                end
            end
        end
    endgenerate
    assign y = ~v[7];
endmodule
