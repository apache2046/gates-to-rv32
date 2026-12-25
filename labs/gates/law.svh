// `LAW(左边, 右边)：把 a、b、c 的 8 种取值都试一遍，看两个式子是不是总相等。
// `define 是文本替换：用到 `LAW 的地方，会先换成下面这一整段，再编译。`"L`" 把式子本身变成一段文字
`define LAW(L, R) \
    begin \
        miss = 0; \
        for (int i = 0; i < 8; i++) begin \
            {a, b, c} = i[2:0]; \
            #1; \
            if ((L) !== (R)) begin \
                if (miss == 0) \
                    $display("  ✗  %s  和  %s  不相等：a=%b b=%b c=%b 时，左边是 %b，右边是 %b", \
                             `"L`", `"R`", a, b, c, L, R); \
                miss++; \
            end \
        end \
        total++; \
        if (miss == 0) $display("  ✓  %s  =  %s", `"L`", `"R`"); \
        else           bad++; \
    end
