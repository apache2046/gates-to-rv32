module sub (input int k = 3, output int y);
    assign y = k;
endmodule
module t;
    int k, y;
    sub u (.k(k), .y(y));
    initial begin
        k = 100;
        #1 if (y == 100) $display("PASS"); else $display("FAIL");
    end
endmodule
