// 队列、动态数组、字符串、枚举：两个仿真器都认的那些操作
`define DO(op, why) op; $display("%s\t%s\t%s", `"op`", all(), why);
`define GET(e, why) $display("%s\t%0d\t%s", `"e`", e, why);
`define STR(e, why) $display("%s\t%s\t%s", `"e`", e, why);
`define AFT(op, e, why) op; $display("%s; %s\t%0d\t%s", `"op`", `"e`", e, why);
`define AFS(op, e, why) op; $display("%s; %s\t%s\t%s", `"op`", `"e`", e, why);
`define HEAD(t) $display("#%s", t);
module show_queue;
    int    q [$];
    int    d [];
    int    x;
    string s, t;
    typedef enum logic [1:0] {IDLE, RUN, STOP} state_t;
    state_t st;

    function automatic string all();                // 把整个队列写成一行字
        all = "";
        for (int i = 0; i < q.size(); i++) all = {all, i == 0 ? "" : " ", $sformatf("%0d", q[i])};
        if (q.size() == 0) all = "（空）";
    endfunction

    initial begin
        `HEAD("队列 int q [$];  右边写的是做完之后队列里有什么")
        `DO(q = '{10, 20, 30},  "赋一串初值")
        `DO(q.push_back(40),    "放到队尾")
        `DO(q.push_front(5),    "插到队头")
        `DO(x = q.pop_front(),  "取走队头：x 得到 5。先进先出就是 push_back 配 pop_front")
        `DO(x = q.pop_back(),   "取走队尾：x 得到 40")
        `DO(q.insert(1, 15),    "插到 1 号位置，后面的往后挪")
        `DO(q.delete(0),        "删掉 0 号")
        `GET(q.size(),          "有几个")
        `GET(q[0],              "队头，只看不取")
        `GET(q[$],              "队尾：$ 就是最后一个的下标")
        `DO(q.delete(),         "不写编号，全部清空")

        `HEAD("动态数组 int d [];  长度在运行时才定")
        `AFT(d = new[4], d.size(),    "4 个，都是 0")
        `AFT(d[3] = 7, d.size(),      "像普通数组一样用，个数不变")
        `AFT(d = new[6](d), d.size(), "换成 6 个，原来的照抄过来")
        `GET(d[3],                    "旧的内容还在")

        `HEAD("字符串：s = \"fifo_full\"，t = \"_early\"")
        s = "fifo_full";
        t = "_early";
        `GET(s.len(),           "长度")
        `STR(s.substr(5, 8),    "第 5 到第 8 个字符，从 0 数，两头都算")
        `STR({s, t},            "拼接")
        `GET(s == t,            "可以直接比较；要按格式拼，用 $sformatf，写法和 $display 一样")

        `HEAD("枚举 {IDLE, RUN, STOP}，st = RUN")
        st = RUN;
        `STR(st.name(),         "名字")
        `AFS(st = st.next(), st.name(), "下一个")
        `AFS(st = st.next(), st.name(), "再下一个：绕回第一个")
        `GET(st.num(),          "一共几个")
    end
endmodule
