// 自检用的宏，每个特性文件的测试台都 `include 这一份。
//   `CHECK(得到的, 应有的)    整数、向量：不相等就记一笔错
//   `CHECKS(得到的, 应有的)   字符串
//   `DONE                     报告 PASS 或 FAIL，结束仿真
// 期望值一律是写测试的人按语言标准推算出来的常数，不从被测的写法里算。
int errors = 0;

`ifdef YOSYS
`define AT 0
`else
`define AT `__LINE__
`endif

`define CHECK(got, want) \
    if ((got) !== (want)) begin \
        errors = errors + 1; \
        $display("FAIL  第 %0d 行：得到 %0d，应为 %0d", `AT, got, want); \
    end

`define CHECKS(got, want) \
    if (got != want) begin \
        errors = errors + 1; \
        $display("FAIL  第 %0d 行：得到 \"%s\"，应为 \"%s\"", `AT, got, want); \
    end

`define DONE \
    begin \
        if (errors == 0) $display("PASS"); \
        else             $display("FAIL  共 %0d 处不对", errors); \
        $finish; \
    end
