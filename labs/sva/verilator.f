// 这个目录里用 Verilator 仿真时共用的参数。用法：verilator -f verilator.f --top-module tb_x -Mdir build/v_x x.sv tb_x.sv
--binary            // 直接生成可执行文件（-Mdir 那个目录里的 sim）
-o sim
--timing            // 测试台里有 #10、@(negedge clk)
--assert            // 打开断言（5.055 默认就是开的，写上更清楚）
--coverage-user     // 打开 cover。不加这一条，cover 会被整条丢掉，而且没有任何提示
-Wno-fatal          // 警告不当成错误：静态检查另外做（make lint-…）
-Wno-DECLFILENAME
// 下面几条只为编译得快：仿真都很短，不值得花时间优化。要跑几百万个周期时去掉它们
-j 2
-MAKEFLAGS OPT_FAST=-O0
-MAKEFLAGS OPT_SLOW=-O0
-MAKEFLAGS OPT_GLOBAL=-O0
