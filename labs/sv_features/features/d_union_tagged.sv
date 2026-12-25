// @title 带标签的联合体 union tagged 与 case matches
// @kind  design
`ifndef ONLY_TB
module dut (input logic is_reg, input logic [7:0] v, output logic [8:0] y);
    typedef union tagged packed {
        logic [4:0] Reg;
        logic [7:0] Imm;
    } opnd_t;
    opnd_t o;
    always_comb begin
        if (is_reg) o = tagged Reg (v[4:0]);
        else        o = tagged Imm (v);
        case (o) matches
            tagged Reg .r: y = {4'b1000, r};
            tagged Imm .i: y = {1'b0, i};
            default:       y = '0;
        endcase
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic is_reg = 1;
    logic [7:0] v = 8'hE5;
    logic [8:0] y;
    dut u (.is_reg(is_reg), .v(v), .y(y));
    initial begin
        #1 `CHECK(y, 9'b1000_00101)
        is_reg = 0;
        #1 `CHECK(y, 9'h0E5)
        `DONE
    end
endmodule
`endif
