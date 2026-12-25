module t;
    logic [15:0] x = 16'h4142;
    string s;
    initial begin
        s = "";
        for (int i = 1; i >= 0; i--) s = {s, $sformatf("%c", x[8*i +: 8])};
        if (s == "AB") $display("PASS"); else $display("FAIL");
    end
endmodule
