// 老写法 always @*：同样漏了一条路，但没有说明想要的是哪一种电路
module star (input logic en, input logic [7:0] d, output logic [7:0] q);
    always @*
        if (en) q = d;
endmodule
