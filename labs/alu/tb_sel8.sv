// sel8 的测试台：8 路放随机数，每一路都选到
`timescale 1ns/1ps
module tb_sel8;
    logic [7:0][31:0] d;
    logic [2:0]       sel;
    logic [31:0]      y_code, y_hot;
    int               bad = 0;

    sel8 dut (.d(d), .sel(sel), .y_code(y_code), .y_hot(y_hot));

    initial begin
        for (int i = 0; i < 4000; i++) begin
            for (int k = 0; k < 8; k++) d[k] = $urandom;
            sel = i[2:0];
            #1;
            if (y_code !== d[sel]) bad++;
            if (y_hot  !== d[sel]) bad++;
        end
        if (bad != 0) begin
            $display("FAIL  sel8：错了 %0d 处", bad);
            $fatal(1);
        end
        $display("PASS  sel8：4000 组，两种接法选出来的都对");
        $finish;
    end
endmodule
