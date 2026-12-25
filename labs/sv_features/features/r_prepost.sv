// @title pre_randomize 与 post_randomize
module tb;
    `include "check.svh"
    class pkt;
        rand bit [7:0] data [4];
        bit [7:0] sum;
        int       calls = 0;
        function void pre_randomize();
            calls++;
        endfunction
        function void post_randomize();              // 随机完再算校验和
            sum = 0;
            foreach (data[i]) sum += data[i];
        endfunction
    endclass
    pkt p;
    initial begin
        p = new;
        repeat (5) void'(p.randomize());
        `CHECK(p.calls, 5)
        `CHECK(p.sum, 8'(p.data[0] + p.data[1] + p.data[2] + p.data[3]))
        `CHECK((p.data[0] == p.data[1] && p.data[1] == p.data[2] && p.data[2] == p.data[3]), 1'b0)
        `DONE
    end
endmodule
