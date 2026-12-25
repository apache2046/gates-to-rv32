// custom_unit 的测试台：先是几组专挑边界的数，再随机，标准答案用整数一对一对地算。
// 没有 start 的周期里，操作数和 funct3 照样乱变：流水线里来来往往的是别的指令，单元不许理会。
`timescale 1ns/1ps
module tb_custom_unit;
    logic        clk = 1'b0, rst = 1'b1, start = 1'b0, done, bad;
    logic [2:0]  funct3 = 3'd0;
    logic [6:0]  funct7 = 7'd0;
    logic [31:0] rs1 = 32'd0, rs2 = 32'd0, result;
    custom_unit dut (.*);
    always #5 clk = ~clk;

    int seed = 1, count = 0, acc = 0;                    // acc：测试台自己记的累加器

    // 把一个字节当有符号数读：128 以上的减去 256。不用 $signed，免得和设计犯同一个错
    function automatic int s8(input logic [7:0] b);
        s8 = (b >= 8'd128) ? int'({24'd0, b}) - 256 : int'({24'd0, b});
    endfunction
    function automatic int dot(input logic [31:0] a, input logic [31:0] b);
        dot = 0;
        for (int i = 0; i < 4; i++) dot = dot + s8(a[8*i +: 8]) * s8(b[8*i +: 8]);
    endfunction

    // 发一条指令，核对结果，再空几个周期
    task automatic insn(input logic [2:0] f, input logic [31:0] a, input logic [31:0] b);
        int want;
        @(negedge clk);
        start = 1'b1; funct3 = f; funct7 = 7'd0; rs1 = a; rs2 = b;
        case (f)
            3'd0:    want = dot(a, b);
            3'd1:    begin acc = acc + dot(a, b); want = acc; end
            default: begin want = acc; acc = a; end
        endcase
        #1;
        if (bad !== 1'b0 || done !== 1'b1) $fatal(1, "FAIL  custom_unit：funct3=%0d，bad=%b done=%b", f, bad, done);
        if (result !== want)
            $fatal(1, "FAIL  custom_unit：funct3=%0d rs1=%h rs2=%h，得到 %0d，应当是 %0d", f, a, b, $signed(result), want);
        count++;
        repeat (int'($unsigned($random(seed)) % 3)) begin
            @(negedge clk);
            start = 1'b0; funct3 = 3'($random(seed)); rs1 = $random(seed); rs2 = $random(seed);
        end
    endtask

    initial begin
        $dumpfile("build/custom_unit.vcd");
        $dumpvars(0, tb_custom_unit);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        insn(3'd2, 32'd100, 32'd0);                      // 累加器从 100 起
        insn(3'd1, 32'h04_03_02_01, 32'h01_01_01_01);    // + 10
        insn(3'd1, 32'hff_ff_ff_ff, 32'h28_1e_14_0a);    // − 100
        insn(3'd2, 32'd0, 32'd0);                        // 取出 10，清零
        insn(3'd0, 32'h7f_7f_7f_7f, 32'h7f_7f_7f_7f);    // 127 × 127 × 4
        insn(3'd0, 32'h80_80_80_80, 32'h7f_7f_7f_7f);    // 最小的结果
        insn(3'd0, 32'h80_80_80_80, 32'h80_80_80_80);    // 最大的结果：65536
        repeat (20000) insn(3'($unsigned($random(seed)) % 3), $random(seed), $random(seed));
        // 不认识的编码要报出来
        for (int f = 3; f < 8; f++) begin
            @(negedge clk); start = 1'b0; funct3 = 3'(f); #1;
            if (bad !== 1'b1) $fatal(1, "FAIL  custom_unit：funct3=%0d 应当报 bad", f);
        end
        funct3 = 3'd0; funct7 = 7'd1; #1;
        if (bad !== 1'b1) $fatal(1, "FAIL  custom_unit：funct7=1 应当报 bad");
        $display("PASS  custom_unit：%0d 条指令", count);
        $finish;
    end
endmodule
