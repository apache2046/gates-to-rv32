// 自己写的随机数：同一个种子，换仿真器、换版本都是同一串，失败了一定能重现
// 用法：在测试台模块里 `include "verif/rnd.svh"，开头写 seed = 种子（不能是 0）
logic [31:0] seed = 32'd1;

function automatic logic [31:0] rnd();                  // xorshift32：三次移位、三次异或
    seed ^= seed << 13;
    seed ^= seed >> 17;
    seed ^= seed << 5;
    rnd = seed;
endfunction

function automatic int range(input int lo, input int hi);       // lo 到 hi，两头都算
    range = lo + int'(rnd() % 32'(hi - lo + 1));
endfunction

function automatic logic chance(input int pct);                 // 有百分之 pct 的机会是 1
    chance = range(0, 99) < pct;
endfunction

function automatic logic [31:0] corner();               // 一半的机会给最容易出错的几个值
    case (range(0, 9))
        0:       corner = 32'h0000_0000;
        1:       corner = 32'h0000_0001;
        2:       corner = 32'hffff_ffff;
        3:       corner = 32'h7fff_ffff;
        4:       corner = 32'h8000_0000;
        default: corner = rnd();
    endcase
endfunction
