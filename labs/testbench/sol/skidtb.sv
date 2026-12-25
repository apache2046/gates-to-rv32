// 练习 skidtb 的参考答案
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

    logic [7:0] model [$];
    logic [7:0] want;
    int         took = 0, gave = 0;

    task automatic fail(input string why);
        $display("FAIL  skid：%0d ns，%s", $time, why);
        $fatal(1);
    endtask

    logic took_now;                             // 刚过去的那个上升沿，手里的数被收走了
    always @(posedge clk) begin
        took_now <= !rst && in_valid && in_ready;
        if (!rst) begin
            if (in_valid && in_ready) begin
                model.push_back(in_data);
                took++;
            end
            if (out_valid && out_ready) begin
                gave++;
                if (model.size() == 0)
                    fail($sformatf("第 %0d 个是 %h，可是收下的都已经送完了", gave, out_data));
                want = model.pop_front();
                if (out_data !== want)
                    fail($sformatf("第 %0d 个是 %h，应当是 %h", gave, out_data, want));
            end
        end
    end

    initial begin
        rst = 1'b1; in_valid = 1'b0; in_data = '0; out_ready = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            if (!in_valid || took_now) begin
                in_valid = rnd() % 100 < 70;
                in_data  = 8'(rnd());
            end
            out_ready = rnd() % 100 < 60;
            @(negedge clk);
        end
        // 里面最多存一个；3000 个周期、下游六成的时间肯收，少说也该过去一千个
        if (took - gave > 1) fail($sformatf("收下 %0d 个，只送出 %0d 个", took, gave));
        if (gave < 1000)     fail($sformatf("3000 个周期只送出 %0d 个", gave));
        $display("PASS  skid：收下 %0d 个，送出 %0d 个", took, gave);
        $finish(0);
    end
endmodule
