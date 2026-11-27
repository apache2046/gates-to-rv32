// 附录 A1 的反面例子：每个模块是一种常见的错误写法。`make bad-NAME` 看工具对它说什么。

// 1. 组合逻辑漏了分支：en 为 0 时 q 是多少？没说，只能“保持原值”，于是多出一个锁存器
module bad_latch (
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_comb begin
        if (en) q = d;
    end
endmodule

// 2. 一根线两个驱动：两段代码都给 y 赋值
module bad_multidrive (
    input  logic a,
    input  logic b,
    output logic y
);
    assign y = a;
    assign y = b;
endmodule

// 3. 进位丢了：a + b 按 8 位算（式子里最宽的就是 8 位），第 9 位的进位在右移之前就没了
module bad_width (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] avg
);
    assign avg = (a + b) >> 1;
endmodule

// 4. 时序逻辑里用了阻塞赋值：本想交换 a 和 b，结果两个都变成了 b
module bad_blocking (
    input  logic       clk,
    input  logic       load,
    input  logic [7:0] x,
    input  logic [7:0] y,
    output logic [7:0] a,
    output logic [7:0] b
);
    always_ff @(posedge clk) begin
        if (load) begin
            a = x;
            b = y;
        end else begin
            a = b;
            b = a;
        end
    end
endmodule

// 5. 组合环：y 的新值取决于它自己，没有触发器隔开
module bad_loop (
    input  logic       en,
    output logic [3:0] y
);
    assign y = en ? y + 4'd1 : 4'd0;
endmodule
