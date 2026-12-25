// 练习 skidtb：给 skid.sv 写一个随机测试台。时钟、复位、随机数、激励都写好了，缺的是判断对错的那一半。
// 裁判：正确的 skid.sv 必须 PASS；四份写错的必须 FAIL，其中有一份收下一个数之后就再也没有动静。
//   make ex-skidtb
`timescale 1ns/1ps
module tb_skid;
    logic       clk = 1'b0;
    logic       rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    skid #(.WIDTH(8)) dut (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h1234_5678;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // TODO 1：参考模型。声明一个队列；再数一数收下了几个、送出了几个

    logic took_now;                             // 刚过去的那个上升沿，上游手里的数被收走了（激励要用）
    always @(posedge clk) begin
        took_now <= !rst && in_valid && in_ready;
        if (!rst) begin
            // TODO 2：in_valid && in_ready：一个数被收下了，记进队列
            // TODO 3：out_valid && out_ready：下游拿到一个数，它应当等于队首
            //         数据可以当场穿过去，所以同一个沿上要先记、后比
        end
    end

    initial begin
        rst = 1'b1; in_valid = 1'b0; in_data = '0; out_ready = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            if (!in_valid || took_now) begin    // 上游守规矩：举起 valid 之后，没被收下就不撤、不改
                in_valid = rnd() % 100 < 70;
                in_data  = 8'(rnd());
            end
            out_ready = rnd() % 100 < 60;
            @(negedge clk);
        end
        // TODO 4：3000 个周期过去了，该送出来多少个？几乎什么都没有出来，也算对吗？
        $display("PASS  skid");
        $finish(0);
    end
endmodule
