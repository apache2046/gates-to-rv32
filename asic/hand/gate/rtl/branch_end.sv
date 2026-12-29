// 分支比较器的最后几个门，交给工具。树只管第 30 到 0 位，送来三根低有效的线：
//   top   第 30 位 a <= b      h   Ling 的伪进位，低 31 位 a < b 就是 top && h      all   第 29 到 0 位都是 a[i] <= b[i]
// 最高位 a、b 直接进来：两个最高位不同时，由它们决定大小，有符号和无符号正好相反。
module branch_end (
    input  logic       h_n, all_n, top_n, a, b,
    input  logic [2:0] f3,
    output logic       cond
);
    logic low, same, v;
    assign low  = !top_n && !h_n;
    assign same = !top_n && !all_n && h_n;                              // 每一位都 a <= b，又不是 a < b，就是相等
    always_comb begin
        if (f3[2:1] == 2'b00) v = a == b && same;
        else if (a == b)      v = low;
        else                  v = f3[1] ? b : a;
        cond = v ^ (f3[0] || f3[2:1] == 2'b01);
    end
endmodule
