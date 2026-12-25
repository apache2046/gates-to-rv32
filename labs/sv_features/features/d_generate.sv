// @title generate：for / if / case 生成结构
// @kind  design
`ifndef ONLY_TB
module inv_or_buf #(parameter int KIND = 0) (input logic a, output logic y);
    case (KIND)
        0:       assign y = a;
        1:       assign y = ~a;
        default: assign y = 1'b0;
    endcase
endmodule

module dut #(parameter int N = 6) (input logic [N-1:0] a, output logic [N-1:0] y, output logic odd);
    logic [N:0] acc;
    assign acc[0] = 1'b0;
    for (genvar i = 0; i < N; i++) begin : g_bit
        if (i < 4) begin : g_lo
            inv_or_buf #(.KIND(i % 2)) u (.a(a[i]), .y(y[i]));
        end else begin : g_hi
            assign y[i] = 1'b1;
        end
        assign acc[i+1] = acc[i] ^ a[i];
    end
    assign odd = acc[N];
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [5:0] a = 6'b010011, y;
    logic odd;
    dut u (.a(a), .y(y), .odd(odd));
    initial begin
        #1 `CHECK(y, 6'b111001) `CHECK(odd, 1'b1)
        `DONE
    end
endmodule
`endif
