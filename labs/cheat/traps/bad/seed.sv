// 工具：Icarus
// 现象：算错
// 说明：`$urandom(种子)` 会改写那个变量。把循环变量当种子传进去，循环就乱了
// 改法：先抄到一个专门的变量里
module t;
    int n = 0, x;
    initial begin
        for (int i = 0; i < 4; i++) begin
            x = $urandom(i);
            n++;
            if (n > 100) break;
        end
        if (n == 4) $display("PASS");
        else        $display("FAIL");
    end
endmodule
