`timescale 1ns/1ps
// rvdiv 的测试台。普通情况用语言自带的 / 和 %（取整方向和 RISC-V 一样，朝 0），两种特例照手册的表写死
module tb_rvdiv;
    logic [31:0] a, b, y;
    logic [1:0]  op;
    int          bad = 0, total = 0;

    rvdiv dut (.a(a), .b(b), .op(op), .y(y));

    localparam logic [31:0] CORNERS [8] = '{
        32'h0000_0000, 32'h0000_0001, 32'hFFFF_FFFF, 32'h7FFF_FFFF,
        32'h8000_0000, 32'h0000_0007, 32'hFFFF_FFF9, 32'h0000_0002};

    function automatic logic [31:0] model(input logic [1:0] k,
                                          input logic [31:0] x, input logic [31:0] z);
        if (z == 32'd0)                                            // 除以 0：商全 1，余数是被除数
            model = k[1] ? x : 32'hFFFF_FFFF;
        else if (!k[0] && x == 32'h8000_0000 && z == 32'hFFFF_FFFF) // 溢出：商是被除数，余数 0
            model = k[1] ? 32'd0 : 32'h8000_0000;
        else
            case (k)
                2'b00:   model = $signed(x) / $signed(z);
                2'b01:   model = x / z;
                2'b10:   model = $signed(x) % $signed(z);
                default: model = x % z;
            endcase
    endfunction

    task automatic check(input logic [31:0] x, input logic [31:0] z);
        for (int k = 0; k < 4; k++) begin
            a = x; b = z; op = k[1:0];
            #1;
            total++;
            if (y !== model(op, x, z)) begin
                if (bad < 4)
                    $display("  op=%b  %0d ÷ %0d：y=%h，应当是 %h",
                             op, $signed(a), $signed(b), y, model(op, x, z));
                bad++;
            end
        end
    endtask

    task automatic show(input int x, input int z);
        logic signed [31:0] sq, sr;
        a = x; b = z;
        op = 2'b00; #1; sq = y;
        op = 2'b10; #1; sr = y;
        $display("  div %0d, %0d = %0d    rem = %0d", x, z, sq, sr);
    endtask

    initial begin
        show( 7,  2);
        show(-7,  2);
        show( 7, -2);
        show(-7, -2);
        show(-7,  0);
        show(32'h8000_0000, -1);
        for (int i = 0; i < 8; i++) for (int j = 0; j < 8; j++) check(CORNERS[i], CORNERS[j]);
        for (int i = 0; i < 500; i++) check($urandom, $signed($urandom) >>> ($urandom % 32));
        if (bad != 0) begin
            $display("FAIL  rvdiv：%0d 组里错了 %0d 组", total, bad);
            $fatal(1);
        end
        $display("PASS  rvdiv：%0d 组全部正确", total);
        $finish;
    end
endmodule
