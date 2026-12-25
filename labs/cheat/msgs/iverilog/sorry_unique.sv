// 找：unique/unique0 qualities are ignored
// 意思：*无害*。它没有完整地检查 `unique` 的承诺，电路的功能不受影响
// 办法：不用管；要查 `unique`，用 Verilator
module t (input logic [1:0] s, output logic [3:0] y);
    always_comb begin
        unique case (s)
            2'd0: y = 4'd1;
            2'd1: y = 4'd2;
            2'd2: y = 4'd4;
            default: y = 4'd8;
        endcase
    end
endmodule
