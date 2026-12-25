module t;
    int n = 0, x, s;
    initial begin
        for (int i = 0; i < 4; i++) begin
            s = i;
            x = $urandom(s);
            n++;
        end
        if (n == 4) $display("PASS");
        else        $display("FAIL");
    end
endmodule
