// 工具：Icarus
// 现象：不认
// 说明：没有写 `packed` 的结构体。Yosys 自带的前端也不认
// 改法：写成 `struct packed`
module t;
    typedef struct { logic [7:0] a; logic b; } pair_t;
    pair_t p;
    initial begin p.a = 8'd7; p.b = 1'b1; if (p.a == 8'd7) $display("PASS"); end
endmodule
