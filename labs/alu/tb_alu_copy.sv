// 一份不可信的测试台：参考模型是从设计里抄来的，连括号都一样。只测两种右移
`timescale 1ns/1ps
module tb_alu_copy;
    import alu_pkg::*;

    logic [31:0] a, b, y, want;
    alu_op_t     op;
    int          bad = 0;

    alu dut (.a(a), .b(b), .op(op), .y(y));

    initial begin
        for (int i = 0; i < 4000; i++) begin
            op = i[0] ? ALU_SRA : ALU_SRL;
            a  = $urandom;
            b  = $urandom;
            #1;
            want = (op == ALU_SRA) ? $signed(a) >>> b[4:0] : a >> b[4:0];
            if (y !== want) begin
                if (bad < 2) $display("  %-8s a=%h b=%h：y=%h，应当是 %h", op.name(), a, b, y, want);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  alu_copy：4000 组里错了 %0d 组", bad);
            $fatal(1);
        end
        $display("PASS  alu_copy：4000 组全部正确");
        $finish;
    end
endmodule
