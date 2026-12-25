// 让 go 在随机的时刻来回变 1000 次，每个周期都看状态机是不是还“恰好有一位是 1”。坏了就记一笔，复位，再接着来。
`timescale 1ns/1ps
module tb_onehot;
    logic       clk = 1'b0, rst = 1'b1, go = 1'b0;
    logic [2:0] st;

    onehot dut (.clk, .rst, .go, .st);

    always #5 clk = ~clk;

    localparam int N = 1000;
    int broken = 0;

    always @(posedge clk) begin
        #1;
        if (!rst && $countones(st) != 1) begin
            broken++;
            if (broken <= 3) begin
                if (st == 3'b000) $display("  %0.0f ns：st = %b，哪个状态都不是", $realtime, st);
                else              $display("  %0.0f ns：st = %b，同时在两个状态里", $realtime, st);
            end
            if (broken == 1) begin
                #40 $dumpoff;                               // 波形记到第一次出错之后几个周期为止
            end
            @(negedge clk) rst = 1'b1;
            @(negedge clk) rst = 1'b0;
        end
    end

    initial begin
        cdc_sim::init();
        $dumpfile("build/onehot.vcd");
        $dumpvars(0, tb_onehot);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        for (int i = 0; i < N; i++) begin
            #(60.0 + cdc_sim::rnd_ns(10.0));
            go = ~go;
        end
        #100;
        $display("go 变了 %0d 次，状态机坏掉 %0d 次", N, broken);
        if (broken != 0) begin
            $display("FAIL  onehot：状态机进了不存在的状态");
            $fatal(1, "独热码不再独热");
        end
        $display("PASS  onehot");
        $finish;
    end
endmodule
