module tb;
    logic [7:0] a, b, y, want;
    int         errors = 0;
    avg dut (.*);

    initial begin
        repeat (1000) begin
            a = 8'($urandom);
            b = 8'($urandom);
            #1;
            want = 8'((int'(a) + int'(b)) / 2);
            if (y !== want) errors++;
        end
        if (errors == 0) $display("PASS");
        else             $display("FAIL");
        $finish(0);
    end
endmodule
