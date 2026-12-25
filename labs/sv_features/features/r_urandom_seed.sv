// @title $urandom(种子)：同一个种子，后面的一串也相同
module tb;
    `include "check.svh"
    int unsigned x [4], y [4], z [4];
    int seed, same = 0, other = 0, repeated = 0;
    initial begin
        seed = 7;
        x[0] = $urandom(seed);
        for (int i = 1; i < 4; i++) x[i] = $urandom;
        seed = 7;
        y[0] = $urandom(seed);
        for (int i = 1; i < 4; i++) y[i] = $urandom;
        seed = 8;
        z[0] = $urandom(seed);
        for (int i = 1; i < 4; i++) z[i] = $urandom;
        for (int i = 0; i < 4; i++) begin
            if (x[i] == y[i]) same++;
            if (x[i] == z[i]) other++;
            if (i > 0 && x[i] == x[i-1]) repeated++;
        end
        `CHECK(same, 4) `CHECK(other, 0) `CHECK(repeated, 0)
        `DONE
    end
endmodule
