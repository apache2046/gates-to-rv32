// @title 自动分仓：每个值一个，太多就按 auto_bin_max 合并
module tb;
    `include "check.svh"
    typedef enum logic [2:0] {IDLE, READ, WRITE, FLUSH} op_t;
    logic [7:0] x;
    op_t        op;
    covergroup cg_op;
        coverpoint op;                               // 枚举：每个名字一个仓，共 4 个
    endgroup
    covergroup cg_x;
        coverpoint x { option.auto_bin_max = 4; }    // 0–63、64–127、128–191、192–255
    endgroup
    cg_op c1 = new;
    cg_x  c2 = new;
    initial begin
        op = READ;  c1.sample();
        op = WRITE; c1.sample();
        op = IDLE;  c1.sample();
        x = 1;   c2.sample();
        x = 63;  c2.sample();
        x = 200; c2.sample();
        `CHECK(int'(c1.get_inst_coverage() * 100), 7500)
        `CHECK(int'(c2.get_inst_coverage() * 100), 5000)
        `DONE
    end
endmodule
