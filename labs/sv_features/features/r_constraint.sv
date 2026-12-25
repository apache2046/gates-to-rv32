// @title constraint：inside、蕴含 ->、if / else、变量之间的关系
module tb;
    `include "check.svh"
    class pkt;
        rand bit [7:0] addr, len;
        rand bit       wr;
        rand bit [1:0] size;
        constraint c_addr { addr inside {[8'h10:8'h1F], 8'h80}; }
        constraint c_len  { len < addr; len % 4 == 0; }
        constraint c_wr   { wr -> size == 2'd2; if (!wr) size != 2'd3; else len > 8'd4; }
    endclass
    pkt p;
    int bad = 0, n80 = 0, nwr = 0;
    initial begin
        p = new;
        repeat (300) begin
            if (!p.randomize()) bad++;
            if (!((p.addr >= 8'h10 && p.addr <= 8'h1F) || p.addr == 8'h80)) bad++;
            if (p.len >= p.addr || p.len % 4 != 0) bad++;
            if (p.wr && (p.size != 2 || p.len <= 4)) bad++;
            if (!p.wr && p.size == 3) bad++;
            if (p.addr == 8'h80) n80++;
            if (p.wr) nwr++;
        end
        `CHECK(bad, 0) `CHECK((n80 > 0), 1'b1) `CHECK((nwr > 0 && nwr < 300), 1'b1)
        `DONE
    end
endmodule
