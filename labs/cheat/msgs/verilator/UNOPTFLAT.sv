// 找：%Warning-UNOPTFLAT
// 意思：组合逻辑绕了一圈回到自己
// 办法：真的是环：中间补一级触发器。假的环（一个向量的低位算出高位）：拆成几个信号，或者确认之后单独关掉这一条
module t (input logic en, output logic [3:0] y);
    assign y = en ? y + 4'd1 : 4'd0;
endmodule
