// 工具：Icarus
// 现象：崩溃
// 说明：`string'(x[8*i +: 8])`：把一段位转成字符再拼成字符串
// 改法：用 `$sformatf("%c", …)`
module t;
    logic [15:0] x = 16'h4142;
    string s;
    initial begin
        s = "";
        for (int i = 1; i >= 0; i--) s = {s, string'(x[8*i +: 8])};
        if (s == "AB") $display("PASS"); else $display("FAIL");
    end
endmodule
