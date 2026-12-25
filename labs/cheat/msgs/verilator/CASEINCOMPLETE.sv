// 找：%Warning-CASEINCOMPLETE
// 意思：`case` 漏了几种取值
// 办法：补上，或者写 `default`
module t (input logic [1:0] s, output logic y);
    always_comb begin
        y = 1'b0;
        case (s)
            2'd0: y = 1'b1;
            2'd2: y = 1'b1;
        endcase
    end
endmodule
