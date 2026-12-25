// 练习：配对规则。现在的写法谁也不许配对：结果全对，只是和一次一条一样慢。
// 把它补完整。原因的名字见 dual_types.sv 的 why_t；几个原因同时成立时，报哪一个都行
module pair_rule (
    // verilator lint_off UNUSEDSIGNAL
    input  pick_t a,                 // 两个输入用同一种结构体，各有几位用不着
    input  pick_t b,
    // verilator lint_on UNUSEDSIGNAL
    input  logic  b_late,            // b 要用的值，由 EX 段的取数或乘除产生，这个周期还拿不到
    output why_t  why
);
    always_comb begin
        if (!b.valid) why = W_FETCH;      // 队列里没有第二条
        else          why = W_RAW;        // 把这一行换成真正的规则
    end
endmodule
