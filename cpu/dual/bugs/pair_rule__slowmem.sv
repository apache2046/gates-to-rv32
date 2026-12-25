// pair_rule.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 配对规则：a 是老的一条，b 是紧跟在后面的一条。b 能和 a 一起走，why 就是 W_OK，否则是不能的原因。
// 有几个原因同时成立时，报最前面的那个
module pair_rule (
    // verilator lint_off UNUSEDSIGNAL
    input  pick_t a,                 // 两个输入用同一种结构体，各有几位用不着
    input  pick_t b,
    // verilator lint_on UNUSEDSIGNAL
    input  logic  b_late,            // b 要用的值，由 EX 段的取数或乘除产生，这个周期还拿不到
    output why_t  why
);
    logic b_needs_a;                 // b 要读的寄存器，正是 a 要写的
    assign b_needs_a = a.we && ((b.uses_rs1 && b.rs1 == a.rd) || (b.uses_rs2 && b.rs2 == a.rd));

    always_comb begin
        if      (!b.valid)             why = W_FETCH;      // 队列里没有第二条
        else if (a.alone  || b.alone)  why = W_ALONE;      // CSR 一类的指令单独走
        else if (b_needs_a)            why = W_RAW;        // 两条同时执行，a 的结果来不及给 b
        else if (a.mem    || b.mem)    why = W_MEM;        // 访存口只有一个
        else if (a.muldiv && b.muldiv) why = W_MULDIV;     // 乘除部件只有一个
        else if (a.cf     && b.cf)     why = W_CTRL;       // 一个周期只改一次方向
        else if (b_late)               why = W_LATE;       // a 可以走，b 还得等一个周期
        else                           why = W_OK;
    end
endmodule
