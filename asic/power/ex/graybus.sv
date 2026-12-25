// 练习 graybus：地址要经过几毫米长的总线送到远处。地址大多是一个接一个递增的，二进制每次要翻好几根线。
// 改 tx 和 rx，让递增的地址在总线上每次只翻一根，对面收到的还是原来的地址。
module tx (
    input  logic       clk,
    input  logic [7:0] addr,
    output logic [7:0] bus             // 从触发器直接送出去，线上没有毛刺
);
    always_ff @(posedge clk) bus <= addr;
endmodule

module rx (
    input  logic [7:0] bus,
    output logic [7:0] addr
);
    assign addr = bus;
endmodule
