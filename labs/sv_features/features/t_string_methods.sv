// @title 字符串的其他方法：toupper、atoi、atohex、itoa、getc、putc
module tb;
    `include "check.svh"
    string s = "rv32";
    string t;
    initial begin
        t = s.toupper(); `CHECKS(t, "RV32")
        t = "32";  `CHECK(t.atoi(), 32)
        t = "ff";  `CHECK(t.atohex(), 255)
        t.itoa(1234); `CHECKS(t, "1234")
        `CHECK(s.getc(1), 8'h76)
        s.putc(0, "R"); `CHECKS(s, "Rv32")
        `DONE
    end
endmodule
