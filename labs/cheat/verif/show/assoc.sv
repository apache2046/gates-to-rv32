// 关联数组和数组方法：只有 Verilator 认
`define LIST(e, why) begin w = e; $display("%s\t%s\t%s", `"e`", list(w), why); end
`define GET(e, why) $display("%s\t%0d\t%s", `"e`", e, why);
`define AFT(op, e, why) op; $display("%s; %s\t%0d\t%s", `"op`", `"e`", e, why);
`define AFL(op, e, why) \
    begin op; w = e; $display("%s; %s\t%s\t%s", `"op`", `"e`", list(w), why); end
`define HEAD(t) $display("#%s", t);
module show_assoc;
    int          q [$] = '{30, 10, 20, 10};
    int          w [$];
    int          cnt [string];
    string       op;
    logic [31:0] mem [logic [31:0]];

    function automatic string list(input int v [$]);
        list = "";
        foreach (v[i]) list = {list, i == 0 ? "" : " ", $sformatf("%0d", v[i])};
    endfunction

    initial begin
        `HEAD("关联数组 int cnt [string];  按名字计数：两次 cnt[\"add\"]++，一次 cnt[\"sub\"]++，再令 op = \"add\"")
        cnt["add"]++;
        cnt["sub"]++;
        cnt["add"]++;
        op = "add";
        `GET(cnt[op],                   "下标可以是字符串，也可以是任何位宽的整数")
        `GET(cnt.size(),                "存了几个；num() 也行")
        op = "xor";
        `GET(cnt.exists(op),            "op = \"xor\"：有没有这一个")
        `GET(cnt[op],                   "没存过的读出 0，不报错。要紧的地方先问 exists")
        op = "add";
        `AFT(cnt.delete(op), cnt.size(), "op = \"add\"：删掉它，还剩一个")

        `HEAD("拿它当稀疏的存储器 logic [31:0] mem [logic [31:0]];  4 GB 的地址，用到几个占几个")
        mem[32'h8000_0000] = 32'd19;
        mem[32'hffff_fffc] = 32'd7;
        `GET(mem[32'hffff_fffc],        "地址随便写")
        `GET(mem.size(),                "实际只占两个")

        `HEAD("数组方法 int q [$] = '{30, 10, 20, 10};  队列、动态数组、普通数组都能用")
        `GET(q.sum(),                   "求和。位宽跟元素一样，8 位的元素要当心溢出")
        `GET(q.sum() with (int'(item > 15)), "数一数大于 15 的有几个：item 代表每个元素")
        `LIST(q.max(),                  "最大的。得到的是一个队列，用 [0] 取")
        `LIST(q.unique(),               "去掉重复的")
        `LIST(q.find with (item < 25),  "挑出满足条件的")
        `LIST(q.find_index with (item == 10), "满足条件的下标")
        `LIST(q[1:2],                   "取一段")
        `AFL(q.sort(), q,               "从小到大；rsort() 从大到小")
        `AFL(q.reverse(), q,            "前后颠倒")
    end
endmodule
