// 什么时候改输入：四种写法，看触发器在 25 ns 那个上升沿收到的是旧值 0 还是新值 1
`timescale 1ns/1ps
module drive;
    logic clk = 1'b0, d = 1'b0, q;
    int   how = 0;
    always #5 clk = ~clk;                               // 上升沿在 5、15、25、35 ns

    initial begin
        if (!$value$plusargs("how=%d", how)) $display("用 +how= 选一种");
        repeat (2) @(posedge clk);
        case (how)
            1: begin @(negedge clk);    d  = 1'b1; end   // 20 ns，离两个上升沿都远
            2: begin @(posedge clk);    d <= 1'b1; end   // 25 ns，非阻塞
            3: begin @(posedge clk) #1; d  = 1'b1; end   // 26 ns
            4: begin @(posedge clk);    d  = 1'b1; end   // 25 ns，阻塞
            default: ;
        endcase
    end

    always_ff @(posedge clk) q <= d;                    // 被测的触发器
    initial begin
        #26.5 $write("25 ns 收到 %b", q);
        #10   $write("，35 ns 收到 %b\n", q);
        $finish(0);
    end
endmodule
