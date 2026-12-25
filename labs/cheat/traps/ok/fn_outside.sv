module t;
    logic [7:0] a = 8'd1, k = 8'd1, y;
    function automatic logic [7:0] plus(input logic [7:0] x, n);
        plus = x + n;
    endfunction
    assign y = plus(a, k);
    initial begin
        #1 k = 8'd5;
        #1 if (y === 8'd6) $display("PASS");
        else               $display("FAIL");
    end
endmodule
