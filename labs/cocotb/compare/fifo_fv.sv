// 形式验证用的外壳：同一个 FIFO（深度取 4，数据取 4 位，状态空间才不会太大），旁边放一个移位寄存器当参考模型。
// 输入全部不加限制，由求解器替我们去试。断言用立即断言，写在时钟沿上。
module fifo_fv (
    input logic       clk, rst,
    input logic       in_valid, out_ready,
    input logic [3:0] in_data
);
    logic       in_ready, out_valid;
    logic [3:0] out_data;

    fifo #(.WIDTH(4), .DEPTH(4)) dut (.*);

    logic [3:0] model [4];                        // model[0] 是最老的
    logic [2:0] n;                                // 参考模型里有几个
    logic       push, pop;
    assign push = in_valid && in_ready;
    assign pop  = out_valid && out_ready;

    always_ff @(posedge clk) begin
        if (rst) n <= 3'd0;
        else     n <= n + 3'(push) - 3'(pop);
        for (int i = 0; i < 4; i++) begin
            if (pop && push && 3'(i) == n - 3'd1) model[i] <= in_data;
            else if (pop && i < 3)                model[i] <= model[i + 1];
            else if (!pop && push && 3'(i) == n)  model[i] <= in_data;
        end
    end

    logic started = 1'b0;                         // 从复位开始：第一个周期 rst 必须是 1
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);

    always_ff @(posedge clk) if (started && !rst) begin
        assert (out_valid == (n != 3'd0));        // 有东西就要给出来，没有就不许给
        assert (in_ready == (n != 3'd4));         // 没满就要肯收，满了就不许收
        if (out_valid) assert (out_data == model[0]);
    end
endmodule
