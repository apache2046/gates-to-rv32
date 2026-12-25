// @title 读写文件：$fopen、$fwrite、$fscanf、$readmemh
module tb;
    `include "check.svh"
    int f, a, b, n;
    logic [7:0] m [4];
    initial begin
        f = $fopen("build/t_file_io.txt", "w");
        $fwrite(f, "%0d %0h\n", 12, 255);
        $fclose(f);
        f = $fopen("build/t_file_io.txt", "r");
        n = $fscanf(f, "%d %h", a, b);
        `CHECK(n, 2) `CHECK(a, 12) `CHECK(b, 255)
        n = $fscanf(f, "%d", a);
        `CHECK((n < 1), 1'b1) `CHECK(($feof(f) != 0), 1'b1)
        $fclose(f);
        f = $fopen("build/t_file_io.hex", "w");
        $fwrite(f, "11 22\n@3 44\n");
        $fclose(f);
        m[2] = 8'h99;
        $readmemh("build/t_file_io.hex", m);
        `CHECK(m[1], 8'h22) `CHECK(m[2], 8'h99) `CHECK(m[3], 8'h44)
        `DONE
    end
endmodule
