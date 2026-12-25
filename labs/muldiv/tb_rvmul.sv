`timescale 1ns/1ps
// rvmul 的测试台。标准答案换一条路算：先乘绝对值，再按正负号决定要不要取负
module tb_rvmul;
    logic [31:0] a, b, y;
    logic [1:0]  op;
    int          bad = 0, total = 0;

    rvmul dut (.a(a), .b(b), .op(op), .y(y));

    localparam logic [31:0] CORNERS [8] = '{
        32'h0000_0000, 32'h0000_0001, 32'hFFFF_FFFF, 32'h7FFF_FFFF,
        32'h8000_0000, 32'h0000_0003, 32'hFFFF_FFFD, 32'h1234_5678};

    function automatic logic [31:0] model(input logic [1:0] k,
                                          input logic [31:0] x, input logic [31:0] z);
        logic        nx, nz;
        logic [63:0] m;
        nx = x[31] && (k == 2'b01 || k == 2'b10);       // x 当有符号数，而且是负的
        nz = z[31] && (k == 2'b01);
        m  = {32'b0, nx ? -x : x} * {32'b0, nz ? -z : z};
        if (nx != nz) m = -m;
        model = (k == 2'b00) ? m[31:0] : m[63:32];
    endfunction

    task automatic check(input logic [31:0] x, input logic [31:0] z);
        for (int k = 0; k < 4; k++) begin
            a = x; b = z; op = k[1:0];
            #1;
            total++;
            if (y !== model(op, x, z)) begin
                if (bad < 4) $display("  op=%b  %h × %h：y=%h，应当是 %h", op, a, b, y, model(op, x, z));
                bad++;
            end
        end
    endtask

    function automatic string name(input logic [1:0] k);
        case (k)
            2'b00:   name = "mul   ";
            2'b01:   name = "mulh  ";
            2'b10:   name = "mulhsu";
            default: name = "mulhu ";
        endcase
    endfunction

    initial begin
        a = 32'hFFFF_FFFD; b = 32'd5;                   // −3，或者 4294967293
        for (int k = 0; k < 4; k++) begin
            op = k[1:0];
            #1;
            $display("  %s %h × %h：y = %h", name(op), a, b, y);
        end
        for (int i = 0; i < 8; i++) for (int j = 0; j < 8; j++) check(CORNERS[i], CORNERS[j]);
        for (int i = 0; i < 5000; i++) check($urandom, $urandom);
        if (bad != 0) begin
            $display("FAIL  rvmul：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  rvmul：%0d 组全部正确", total);
        $finish;
    end
endmodule
