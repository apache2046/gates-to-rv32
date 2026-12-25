// alu 的测试台，分三段：先用手算的答案核对参考模型，再测边界值，最后测随机数
//   +only=corner 只测边界值；+only=random 只测随机数
`timescale 1ns/1ps
module tb_alu;
    import alu_pkg::*;

    logic [31:0] a, b, y;
    alu_op_t     op, f;
    logic        wrong;
    int          n_corner = 0, bad_corner = 0, n_random = 0, bad_random = 0;
    string       only;

    alu dut (.a(a), .b(b), .op(op), .y(y));

    // 最容易出错的操作数：0、±1、最大正数、最小负数、移位量的边界 31 和 32
    localparam logic [31:0] CORNERS [8] = '{
        32'h0000_0000, 32'h0000_0001, 32'hFFFF_FFFF, 32'h7FFF_FFFF,
        32'h8000_0000, 32'h0000_001F, 32'h0000_0020, 32'hAAAA_5555};
    // a = -100、b = 5 时的 10 个答案，用纸笔算的，次序和 alu_pkg 里一样
    localparam logic [31:0] HAND [10] = '{
        32'hFFFF_FFA1, 32'hFFFF_FF97, 32'hFFFF_F380, 32'h0000_0001, 32'h0000_0000,
        32'hFFFF_FF99, 32'h07FF_FFFC, 32'hFFFF_FFFC, 32'hFFFF_FF9D, 32'h0000_0004};

    // 参考模型：照着运算的定义来算，故意不用 alu.sv 里出现过的写法
    //   加减和比较：先扩到 64 位再算，64 位里不会溢出
    //   移位：一次挪一位，挪 n 次
    function automatic logic [31:0] model(input alu_op_t k,
                                          input logic [31:0] x, input logic [31:0] z);
        logic signed [63:0] sx, sz, ux, uz, r;
        sx = {{32{x[31]}}, x};
        sz = {{32{z[31]}}, z};
        ux = {32'b0, x};
        uz = {32'b0, z};
        r  = 64'sd0;
        case (k)
            ALU_ADD:  r = ux + uz;
            ALU_SUB:  r = ux - uz;
            ALU_SLT:  r = (sx - sz < 0) ? 64'sd1 : 64'sd0;
            ALU_SLTU: r = (ux - uz < 0) ? 64'sd1 : 64'sd0;
            ALU_SLL:  begin r = ux; repeat (z % 32) r = r * 2; end
            ALU_SRL:  begin r = ux; repeat (z % 32) r = {1'b0, r[63:1]}; end
            ALU_SRA:  begin r = sx; repeat (z % 32) r = {r[63], r[63:1]}; end
            ALU_XOR:  for (int i = 0; i < 32; i++) r[i] = (x[i] != z[i]);
            ALU_OR:   for (int i = 0; i < 32; i++) r[i] = (x[i] + z[i] != 0);
            ALU_AND:  for (int i = 0; i < 32; i++) r[i] = (x[i] * z[i] != 0);
            default:  r = 64'sd0;
        endcase
        model = r[31:0];
    endfunction

    // 加一组输入，核对结果，把对错放进 wrong
    task automatic check(input alu_op_t k, input logic [31:0] x, input logic [31:0] z);
        op = k; a = x; b = z;
        #1;
        wrong = (y !== model(k, x, z));
        if (wrong && bad_corner + bad_random < 6)
            $display("  %-8s a=%h b=%h：y=%h，应当是 %h", k.name(), x, z, y, model(k, x, z));
    endtask

    initial begin
        if (!$value$plusargs("only=%s", only)) only = "all";
        $dumpfile("build/alu.vcd");
        $dumpvars(0, tb_alu);
        a = 32'hFFFF_FF9C; b = 32'h0000_0005;
        $display("a = %h（%0d），b = %h（%0d）", a, $signed(a), b, $signed(b));
        op = op.first();                            // 按 alu_pkg 里写的次序，把每种运算走一遍
        for (int i = 0; i < op.num(); i++) begin
            #10;
            $display("  %-8s y = %h", op.name(), y);
            if (model(op, a, b) !== HAND[i]) begin
                $display("FAIL  alu：参考模型自己就错了，%s 应当是 %h，它说是 %h",
                         op.name(), HAND[i], model(op, a, b));
                $fatal(1);
            end
            op = op.next();
        end
        $dumpoff;                                   // 后面的两万组不记波形，免得文件太大

        f = f.first();
        repeat (f.num()) begin
            if (only != "random")
                for (int j = 0; j < 8; j++)
                    for (int k = 0; k < 8; k++) begin
                        check(f, CORNERS[j], CORNERS[k]);
                        n_corner++;
                        bad_corner += int'(wrong);
                    end
            if (only != "corner")
                repeat (2000) begin
                    check(f, $urandom, $urandom);
                    n_random++;
                    bad_random += int'(wrong);
                end
            f = f.next();
        end

        $display("边界值 %0d 组，错 %0d 组；随机数 %0d 组，错 %0d 组", n_corner, bad_corner, n_random, bad_random);
        if (bad_corner + bad_random != 0) begin
            $display("FAIL  alu：%0d 组里错了 %0d 组", n_corner + n_random, bad_corner + bad_random);
            $fatal(1);
        end
        $display("PASS  alu：%0d 组全部正确", n_corner + n_random);
        $finish;
    end
endmodule
