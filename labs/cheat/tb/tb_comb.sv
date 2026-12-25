// 组合逻辑的例子：位宽小的把输入全部试一遍，大的随机试。参考答案用 int 另算，不抄设计里的写法
`timescale 1ns/1ps
module tb_comb;
    int errors = 0, checks = 0;

    task automatic check(input string what, input logic [63:0] got, input logic [63:0] want);
        checks++;
        if (got !== want) begin
            errors++;
            if (errors <= 10) $display("FAIL  %s：得到 %h，应当是 %h", what, got, want);
        end
    endtask

    // ── slices ──
    logic [7:0] sl_a; logic [3:0] sl_n; logic [31:0] sl_w; logic [2:0] sl_i;
    logic [15:0] cat, rep; logic [3:0] hi, nib; logic [7:0] sext, zext; logic [31:0] swap;
    slices u_slices (.a(sl_a), .n(sl_n), .w(sl_w), .i(sl_i),
                     .cat, .rep, .hi, .sext, .zext, .swap, .nib);

    // ── ops ──
    logic [7:0] a, b; logic [2:0] sh;
    logic [7:0] sum, shl, sra; logic [8:0] wide; logic [15:0] prod;
    logic       eq, ltu, lts, parity, both;
    ops u_ops (.a, .b, .sh, .sum, .wide, .prod, .shl, .sra, .eq, .ltu, .lts, .parity, .both);

    // ── satadd、mux2、alu4 ──
    logic signed [7:0] sat; logic [7:0] m2, alu;
    alu_pkg::op_t      op = alu_pkg::OP_ADD;                    // 不给初值，unique case 会在 0 时刻报 x
    satadd #(.W(8)) u_sat (.a(a), .b(b), .y(sat));
    mux2 u_mux2 (.a, .b, .sel(sh[0]), .y(m2));
    alu4 u_alu (.op, .a, .b, .y(alu));

    // ── prienc、lowbit、decoder、popcount ──
    logic [7:0] v, low, hot; logic [1:0] idx; logic found, en; logic [3:0] ones; logic [2:0] di;
    prienc u_pri (.req(v[3:0]), .idx, .found);
    lowbit #(.N(8)) u_low (.req(v), .gnt(low));
    decoder #(.N(8)) u_dec (.en, .idx(di), .hot);
    popcount u_pop (.v, .ones);

    // ── ohmux、max4 ──
    logic [3:0] sel; logic [3:0][7:0] d; logic [7:0] oy, big;
    ohmux #(.N(4), .W(8)) u_oh (.hot(sel), .d, .y(oy));
    max4 u_max (.a(d[0]), .b(d[1]), .c(d[2]), .d(d[3]), .y(big));

    // ── oh2bin：接在译码器后面，编号应当原样回来 ──
    logic [2:0] ob;
    oh2bin #(.N(8)) u_ob (.hot, .idx(ob));

    // ── gray ──
    logic [4:0] bin, g, back, g_prev;
    gray #(.W(5)) u_gray (.bin, .g, .back);

    int ia, ib, isa, isb, r, k, cnt;
    initial begin
        for (int t = 0; t < 2000; t++) begin
            sl_a = 8'($urandom); sl_n = 4'($urandom); sl_w = $urandom; sl_i = 3'($urandom);
            #1;
            check("cat",  cat,  int'(sl_a) * 256 + 90);
            check("rep",  rep,  int'(sl_n) * 4369);                       // 4369 = 0x1111
            check("hi",   hi,   int'(sl_a) / 16);
            r = int'(sl_n) >= 8 ? int'(sl_n) - 16 : int'(sl_n);
            check("sext", sext, {8'(r)});           // 套一层花括号：8'(r) 仍是有符号的，直接传会被符号扩展
            check("zext", zext, sl_n);
            for (k = 0; k < 4; k++) check("swap", swap[8*k +: 8], (sl_w >> (24 - 8*k)) & 255);
            check("nib",  nib,  (sl_w >> (4 * sl_i)) & 15);
        end

        for (ia = 0; ia < 256; ia++) for (ib = 0; ib < 256; ib++) begin
            a = 8'(ia); b = 8'(ib); sh = 3'($urandom); op = alu_pkg::op_t'(2'($urandom));
            isa = ia >= 128 ? ia - 256 : ia;                              // 同样的位按有符号读
            isb = ib >= 128 ? ib - 256 : ib;
            #1;
            check("sum",  sum,  (ia + ib) % 256);
            check("wide", wide, ia + ib);
            check("prod", prod, ia * ib);
            check("shl",  shl,  (ia * (1 << sh)) % 256);
            r = isa >= 0 ? isa / (1 << sh) : -((-isa + (1 << sh) - 1) / (1 << sh));   // 向下取整的除法
            check("sra",  sra,  {8'(r)});
            check("eq",   eq,   ia == ib);
            check("ltu",  ltu,  ia < ib);
            check("lts",  lts,  isa < isb);
            cnt = 0;
            for (k = ia; k > 0; k = k / 2) cnt += k % 2;
            check("parity", parity, cnt % 2);
            check("both", both, ia > 0 && ib > 0);
            r = isa + isb;
            r = r > 127 ? 127 : r < -128 ? -128 : r;
            check("satadd", {sat}, {8'(r)});
            check("mux2", m2,   sh[0] ? ib : ia);
            case (op)
                alu_pkg::OP_ADD: check("alu4 加", alu, (ia + ib) % 256);
                alu_pkg::OP_SUB: check("alu4 减", alu, (ia - ib + 256) % 256);
                alu_pkg::OP_AND: check("alu4 与", alu, a & b);
                default:           check("alu4 或", alu, a | b);
            endcase
        end

        for (ia = 0; ia < 256; ia++) begin
            v = 8'(ia); di = 3'(ia); en = ia[3];
            #1;
            r = -1;
            for (k = 0; k < 8; k++) if (r < 0 && ia[k]) r = k;            // 从低往高找第一个 1
            check("lowbit", low, r < 0 ? 0 : 1 << r);
            check("prienc found", found, ia % 16 != 0);
            if (ia % 16 != 0) check("prienc idx", idx, r);
            check("decoder", hot, en ? 1 << di : 0);
            check("oh2bin", ob, en ? di : 0);
            cnt = 0;
            for (k = 0; k < 8; k++) cnt += int'(ia[k]);
            check("popcount", ones, cnt);
        end

        for (int t = 0; t < 2000; t++) begin
            d = $urandom;
            k = $urandom_range(4);                                        // 4 表示一路都不选
            sel = k == 4 ? 4'b0 : 4'(1 << k);
            #1;
            check("ohmux", oy, k == 4 ? 0 : (d >> (8 * k)) & 255);
            r = 0;
            for (int j = 0; j < 4; j++) if (int'(d[j]) > r) r = int'(d[j]);
            check("max4", big, r);
        end

        for (ia = 0; ia < 32; ia++) begin
            bin = 5'(ia); #1;
            check("gray 转回来", back, ia);
            if (ia > 0) begin
                cnt = 0;
                for (k = 0; k < 5; k++) cnt += int'(g[k] ^ g_prev[k]);
                check("gray 相邻只差一位", cnt, 1);
            end
            g_prev = g;
        end

        if (errors != 0) begin $display("FAIL  tb_comb：%0d 处不符", errors); $fatal(1); end
        $display("PASS  tb_comb：13 个组合逻辑的例子，核对 %0d 次", checks);
        $finish;
    end
endmodule
