// 找：found logic loop
// 意思：组合环
// 办法：中间补一级触发器
module t (input logic en, output logic [3:0] y);
    assign y = en ? y + 4'd1 : 4'd0;
endmodule
