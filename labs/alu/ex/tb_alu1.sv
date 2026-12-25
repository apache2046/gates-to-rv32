// 练习 alu1 的测试台：每种运算测 64 组边界值和 1000 组随机数。标准答案先扩到 64 位再算
`timescale 1ns/1ps
module tb_alu1;
    logic [31:0]        a, b, y;
    logic [2:0]         op;
    logic signed [63:0] sa, sb, ua, ub, want;
    int                 bad = 0, total = 0;

    alu1 dut (.a(a), .b(b), .op(op), .y(y));

    localparam logic [31:0] C [8] = '{32'h0000_0000, 32'h0000_0001, 32'hFFFF_FFFF, 32'h7FFF_FFFF,
                                      32'h8000_0000, 32'h8000_0001, 32'h0000_FFFF, 32'hAAAA_5555};

    task automatic check(input logic [31:0] va, input logic [31:0] vb);
        a = va; b = vb;
        sa = {{32{va[31]}}, va};
        sb = {{32{vb[31]}}, vb};
        ua = {32'b0, va};
        ub = {32'b0, vb};
        #1;
        case (op)
            3'b000:  want = ua + ub;
            3'b001:  want = ua - ub;
            3'b010:  want = ub - ua;
            3'b011:  want = (sa < 0) ? 0 - sa : sa;
            3'b100:  want = (sa < sb) ? 64'sd1 : 64'sd0;
            3'b101:  want = (ua < ub) ? 64'sd1 : 64'sd0;
            3'b110:  want = (sa < sb) ? sa : sb;
            default: want = (sa < sb) ? sb : sa;
        endcase
        total++;
        if (y !== want[31:0]) begin
            if (bad < 6) $display("  op=%b a=%h b=%h：y=%h，应当是 %h", op, a, b, y, want[31:0]);
            bad++;
        end
    endtask

    initial begin
        for (int k = 0; k < 8; k++) begin
            op = k[2:0];
            for (int i = 0; i < 8; i++) for (int j = 0; j < 8; j++) check(C[i], C[j]);
            repeat (1000) check($urandom, $urandom);
        end
        if (bad != 0) begin
            $display("FAIL  alu1：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  alu1：%0d 组全部正确", total);
        $finish;
    end
endmodule
