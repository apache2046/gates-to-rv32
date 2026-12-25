module tb_lutinit;
    logic [3:0] in;
    logic       a, b, c, d, mux, odd, maj;
    logic [2:0] want;
    int         bad [3] = '{0, 0, 0};
    lutinit dut (.*);
    assign {d, c, b, a} = in;
    initial begin
        for (int i = 0; i < 16; i++) begin
            in   = 4'(i);
            #1;
            want = {c ? b : a, ^in, !d && ((a && b) || (a && c) || (b && c))};
            if (mux !== want[2]) bad[0]++;
            if (odd !== want[1]) bad[1]++;
            if (maj !== want[0]) bad[2]++;
        end
        if (bad[0] + bad[1] + bad[2] == 0) $display("PASS  三张真值表都对");
        else $display("FAIL  16 种输入里错了几种：MUX %0d，ODD %0d，MAJ %0d", bad[0], bad[1], bad[2]);
        $finish;
    end
endmodule
