// 测试台骨架。拿去用时改三处：例化、参考模型、激励
`timescale 1ns/1ps
module tb_counter;
    // 信号：接电路输入的由测试台驱动，接输出的只读
    localparam int MAX = 9;
    logic       clk = 1'b0, rst = 1'b1, en = 1'b0;
    logic [3:0] cnt;
    logic       wrap;

    // 被测电路（DUT）
    counter #(.MAX(MAX)) dut (.clk, .rst, .en, .cnt, .wrap);

    // 时钟：周期 10 ns
    always #5 clk = ~clk;

    // 参考模型：换一种思路算。一共使能过几次，除以 10 的余数就是计数值
    int steps = 0;
    always @(posedge clk)
        if (rst)     steps <= 0;
        else if (en) steps <= steps + 1;

    // 核对：记下查了几次、错了几处。用 !== 比，x 也算错
    int checks = 0, errors = 0;
    task automatic check(input string what, input logic [31:0] got, input logic [31:0] want);
        checks++;
        if (got !== want) begin
            errors++;
            if (errors <= 5) $display("%0d ns：%s 得到 %0d，应当是 %0d", $time, what, got, want);
        end
    endtask

    // 主流程：复位、激励、核对、结论
    int n = 1000;
    initial begin
        if ($value$plusargs("n=%d", n)) $display("共 %0d 个周期", n);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (n) begin
            en = $urandom_range(3) != 0;            // 输入在下降沿改，离上升沿最远
            @(posedge clk) #1;                      // 上升沿过后 1 ns，输出已经稳定
            check("cnt", 32'(cnt), steps % (MAX + 1));
            check("wrap", 32'(wrap), 32'(en && steps % (MAX + 1) == MAX));
            @(negedge clk);
        end
        if (errors > 0 || checks == 0)
            $fatal(1, "FAIL  tb_counter：核对 %0d 次，错 %0d 处", checks, errors);
        $display("PASS  tb_counter：核对 %0d 次", checks);
        $finish;
    end

    // 超时：电路卡死时也要有个结论
    initial begin
        repeat (1_000_000) @(posedge clk);
        $fatal(1, "FAIL  tb_counter：一百万个周期了还没有结束");
    end

    // 波形：要看的时候才记，命令行加 +vcd
    initial if ($test$plusargs("vcd")) begin
        $dumpfile("build/tb_counter.vcd");
        $dumpvars(0, tb_counter);
    end
endmodule
