// @title 字符串：len、substr、拼接、比较、$sformatf
module tb;
    `include "check.svh"
    string s = "RV32";
    string t;
    initial begin
        `CHECK(s.len(), 4)
        t = s.substr(2, 3);
        `CHECKS(t, "32")
        t = {s, "I", "MC"};
        `CHECKS(t, "RV32IMC")
        `CHECK((t == "RV32IMC"), 1'b1) `CHECK((s < t), 1'b1)
        `CHECK(s[0], 8'h52)
        t = $sformatf("%04h|%-4d|%4d|%b|%s", 16'hBEE, 7, 42, 3'b101, "x");
        `CHECKS(t, "0bee|7   |  42|101|x")
        `DONE
    end
endmodule
