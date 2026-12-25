// @title 通配相等 ==? 与 !=?
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] insn, output logic is_load, not_add);
    assign is_load = (insn ==? 32'b????_????_????_????_????_????_?000_0011);
    assign not_add = (insn !=? 32'b0000000_?????_?????_000_?????_0110011);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] insn;
    logic is_load, not_add;
    dut u (.insn(insn), .is_load(is_load), .not_add(not_add));
    initial begin
        insn = 32'h0040_A503; #1 `CHECK(is_load, 1'b1) `CHECK(not_add, 1'b1)     // lw
        insn = 32'h00C5_8533; #1 `CHECK(is_load, 1'b0) `CHECK(not_add, 1'b0)     // add
        insn = 32'h40C5_8533; #1 `CHECK(is_load, 1'b0) `CHECK(not_add, 1'b1)     // sub
        `DONE
    end
endmodule
`endif
