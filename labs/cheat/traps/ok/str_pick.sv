module t;
    logic  ok = 1'b1;
    string s, word;
    initial begin
        if (ok) word = "对";
        else    word = "不对，差得很远";
        s = $sformatf("%s", word);
        if (s == "对") $display("PASS");
        else           $display("FAIL");
    end
endmodule
