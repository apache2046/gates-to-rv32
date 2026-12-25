// 工具：Icarus
// 现象：算错
// 说明：用 `? :` 在两个长短不同的字符串里选一个，直接交给 `%s`，中文会印成乱码
// 改法：先存进 `string` 变量，或者用 `if … else`
module t;
    logic  ok = 1'b1;
    string s;
    initial begin
        s = $sformatf("%s", ok ? "对" : "不对，差得很远");
        if (s == "对") $display("PASS");
        else           $display("FAIL");
    end
endmodule
