// 工具：Icarus
// 现象：算错
// 说明：函数读了参数以外的信号，用在 `assign` 里：那个信号变了，它不重算
// 改法：要读的信号都当参数传进去
module t;
    logic [7:0] a = 8'd1, k = 8'd1, y;
    function automatic logic [7:0] plus_k(input logic [7:0] x);
        plus_k = x + k;
    endfunction
    assign y = plus_k(a);
    initial begin
        #1 k = 8'd5;
        #1 if (y === 8'd6) $display("PASS");
        else               $display("FAIL");
    end
endmodule
