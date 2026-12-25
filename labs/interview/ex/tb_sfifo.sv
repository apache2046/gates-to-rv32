// sfifo 的测试台：两种尺寸各跑一份，和一个队列逐周期核对。忙闲比例每 400 个周期换一次，好让它反复地满、反复地空
`timescale 1ns/1ps
module sfifo_check #(
    parameter int W = 8, DEPTH = 16
) (
    input  logic clk, rst, push, pop,
    input  logic [31:0] noise,
    output int   errors, was_full, was_empty, both
);
    logic         full, empty;
    logic [W-1:0] wdata, rdata;
    assign wdata = noise[W-1:0];
    sfifo #(.W(W), .DEPTH(DEPTH)) dut (.*);

    logic [W-1:0] q [$];                 // 参考模型
    always @(posedge clk) begin
        automatic bit room = (q.size() < DEPTH), some = (q.size() > 0);     // 都按时钟沿之前的样子判断
        if (rst) q = {};
        else begin
            if (pop && some)  void'(q.pop_front());
            if (push && room) q.push_back(wdata);
            if (push && pop && room && some) both++;
        end
    end

    task automatic bad(input string why);
        if (errors < 3) $display("  %0t ns（DEPTH = %0d，应当存着 %0d 个）：%s", $time, DEPTH, q.size(), why);
        errors++;
    endtask
    always @(negedge clk) if (!rst) begin
        if (full !== (q.size() == DEPTH))   bad($sformatf("full = %b", full));
        else if (empty !== (q.size() == 0)) bad($sformatf("empty = %b", empty));
        else if (q.size() > 0 && rdata !== q[0]) bad($sformatf("队首是 %h，rdata = %h", q[0], rdata));
        if (q.size() == DEPTH) was_full++;
        if (q.size() == 0)     was_empty++;
    end
    initial begin
        errors = 0;  was_full = 0;  was_empty = 0;  both = 0;
    end
endmodule

module tb_sfifo;
    logic        clk = 1'b0, rst = 1'b1, push = 1'b0, pop = 1'b0;
    logic [31:0] noise = '0;
    int          e1, f1, m1, b1, e2, f2, m2, b2;
    int          p_push, p_pop;

    sfifo_check #(.W(8),  .DEPTH(16)) c1 (.*, .errors(e1), .was_full(f1), .was_empty(m1), .both(b1));
    sfifo_check #(.W(13), .DEPTH(2))  c2 (.*, .errors(e2), .was_full(f2), .was_empty(m2), .both(b2));

    always #5 clk = ~clk;

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/sfifo.vcd");
        $dumpvars(0, tb_sfifo);
        repeat (2) @(negedge clk);
        rst <= 1'b0;
        for (int i = 0; i < 4000; i++) begin
            case ((i / 400) % 5)
                0: begin p_push = 90;  p_pop = 30;  end      // 写得多：会满
                1: begin p_push = 30;  p_pop = 90;  end      // 读得多：会空
                2: begin p_push = 100; p_pop = 100; end      // 又写又读，一刻不停
                3: begin p_push = 100; p_pop = 0;   end      // 只写：满了还在写
                default: begin p_push = 50; p_pop = 50; end
            endcase
            push  <= ($urandom_range(99) < p_push);
            pop   <= ($urandom_range(99) < p_pop);
            noise <= $urandom;
            rst   <= (i == 2222);                            // 半路上复位一次
            @(negedge clk);
        end
        if (e1 + e2 != 0) begin
            $display("FAIL  sfifo：%0d 个周期不对", e1 + e2);
            $fatal(1);
        end
        $display("PASS  sfifo：DEPTH = 16 满过 %0d 个周期、空过 %0d 个；DEPTH = 2 满过 %0d 个、空过 %0d 个；同一个周期又写又读 %0d 次",
                 f1, m1, f2, m2, b1 + b2);
        $finish;
    end
endmodule
