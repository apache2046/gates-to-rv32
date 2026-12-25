// @title case (…) inside：分支里写范围和通配
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] c, output logic [1:0] kind);
    always_comb
        case (c) inside
            [8'h30:8'h39]:                kind = 2'd1;        // 数字
            [8'h41:8'h5A], [8'h61:8'h7A]: kind = 2'd2;        // 字母
            8'b000?_????:                 kind = 2'd3;        // 控制字符
            default:                      kind = 2'd0;
        endcase
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] c;
    logic [1:0] kind;
    int n [4] = '{0, 0, 0, 0};
    dut u (.c(c), .kind(kind));
    initial begin
        for (int i = 0; i < 128; i++) begin
            c = i[7:0];
            #1 n[kind]++;
        end
        `CHECK(n[1], 10) `CHECK(n[2], 52) `CHECK(n[3], 32) `CHECK(n[0], 34)
        `DONE
    end
endmodule
`endif
