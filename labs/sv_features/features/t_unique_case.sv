// @title unique case：没有匹配、匹配多个时要报告
// @expect 先走合法的一次\s*再走不合法的一次[\s\S]*(?i:unique|overlap|no condition|value is unhandled|violat|not full)
module tb;
    logic [1:0] s = 2'd1;
    logic [3:0] y;
    task automatic decode();
        unique case (s)
            2'd0: y = 4'd1;
            2'd1: y = 4'd2;
        endcase
    endtask
    initial begin
        $display("先走合法的一次");
        decode();
        $display("再走不合法的一次");
        s = 2'd3;
        decode();
        #1 $finish;
    end
endmodule
