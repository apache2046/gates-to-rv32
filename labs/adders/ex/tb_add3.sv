`timescale 1ns/1ps
module tb_add3;
    logic [7:0] x, y, z;
    logic [9:0] sum;
    int         errors = 0, tried = 0;

    add3 dut (.*);

    task automatic one(input logic [7:0] tx, input logic [7:0] ty, input logic [7:0] tz);
        x = tx; y = ty; z = tz;
        #1;
        tried++;
        if (int'(sum) !== int'(tx) + int'(ty) + int'(tz)) begin
            if (errors < 4) $display("  %0d + %0d + %0d 得到 %0d，应当是 %0d", tx, ty, tz, sum, int'(tx) + int'(ty) + int'(tz));
            errors++;
        end
    endtask

    logic [7:0] v [6];
    initial begin
        v[0] = 8'd0; v[1] = 8'd1; v[2] = 8'd127; v[3] = 8'd128; v[4] = 8'd254; v[5] = 8'd255;
        foreach (v[i]) foreach (v[j]) foreach (v[k]) one(v[i], v[j], v[k]);
        for (int i = 0; i < 20000; i++) one(8'($urandom), 8'($urandom), 8'($urandom));
        if (errors != 0) $fatal(1, "FAIL  add3：%0d 组里有 %0d 组不对", tried, errors);
        $display("PASS  add3：%0d 组全部正确", tried);
        $finish;
    end
endmodule
