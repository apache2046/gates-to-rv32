`timescale 1ns/1ps
module tb_alu;
    import alu_pkg::*;

    logic [31:0] a, b, y;
    alu_op_t     op;
    int          errors = 0, total = 0;

    alu dut (.*);

    // 参考模型：每种运算都用语言自带的运算符直接写，不共用任何中间结果
    function automatic logic [31:0] model(input alu_op_t f, input logic [31:0] x, input logic [31:0] z);
        case (f)
            ALU_ADD:  return x + z;
            ALU_SUB:  return x - z;
            ALU_SLL:  return x << z[4:0];
            ALU_SLT:  return {31'b0, $signed(x) < $signed(z)};
            ALU_SLTU: return {31'b0, x < z};
            ALU_XOR:  return x ^ z;
            ALU_SRL:  return x >> z[4:0];
            ALU_SRA:  return $signed(x) >>> z[4:0];
            ALU_OR:   return x | z;
            default:  return x & z;
        endcase
    endfunction

    localparam alu_op_t OPS [10] = '{ALU_ADD, ALU_SUB, ALU_SLL, ALU_SLT, ALU_SLTU, ALU_XOR, ALU_SRL, ALU_SRA, ALU_OR, ALU_AND};
    // 最容易出错的操作数：0、±1、最大正数、最小负数、移位量的边界
    localparam logic [31:0] CORNERS [8] = '{32'h0000_0000, 32'h0000_0001, 32'hFFFF_FFFF, 32'h7FFF_FFFF,
                                           32'h8000_0000, 32'h0000_001F, 32'h0000_0020, 32'hAAAA_5555};

    task automatic check(input alu_op_t f, input logic [31:0] x, input logic [31:0] z);
        op = f; a = x; b = z; #1;
        total++;
        if (y !== model(f, x, z)) begin
            if (errors < 6) $display("FAIL  %-8s a=%h b=%h  y=%h，期望 %h", f.name(), x, z, y, model(f, x, z));
            errors++;
        end
    endtask

    initial begin
        $dumpfile("build/alu.vcd");
        $dumpvars(0, tb_alu);
        for (int i = 0; i < 10; i++) begin
            for (int j = 0; j < 8; j++)
                for (int k = 0; k < 8; k++) check(alu_op_t'(OPS[i]), CORNERS[j], CORNERS[k]);
            repeat (2000) check(alu_op_t'(OPS[i]), $urandom, $urandom);
        end
        if (errors != 0) $fatal(1, "alu：%0d / %0d 组不对", errors, total);
        // 同一对操作数走一遍 10 种运算
        a = 32'hFFFF_FFF0; b = 32'h0000_0003;
        $display("a = %h (%0d)   b = %h (%0d)", a, $signed(a), b, $signed(b));
        for (int i = 0; i < 10; i++) begin
            op = alu_op_t'(OPS[i]); #1;
            $display("  %-8s y = %h", op.name(), y);
        end
        $display("PASS  alu：%0d 组全部正确", total);
        $finish;
    end
endmodule
