// 只在仿真里用的包：一枚硬币，和测试台要用的随机数。
// 普通的 RTL 仿真里，触发器总是“该采到哪个值就采到哪个值”。真实电路里，输入如果在时钟沿之前很近的地方才变，
// 这个沿采到旧值还是新值说不准。编译时加 -DCDC_SIM（也就是 make … META=1），各模块里用到 late() 的那段模型才起作用。
package cdc_sim;
    real         window = 1.0;              // “很近”有多近（ns）。真正的窗口只有几十皮秒，取 1 ns 是有意放大，好让仿真碰得到
    real         late0  = 0.0;              // wires.sv 里第 0 根线比别的晚到多少（ns）
    int unsigned coin_s = 32'h2545_F491;    // 硬币的状态
    int unsigned rnd_s  = 32'h85EB_CA6B;    // 测试台激励用的随机数，和硬币各用各的

    // 32 位 xorshift：种子固定，每次运行、换哪个仿真器都是同一串
    function automatic int unsigned step(input int unsigned s);
        s ^= s << 13;
        s ^= s >> 17;
        s ^= s << 5;
        return s;
    endfunction

    // 给触发器的模型用。age：输入最近一次变化到时钟沿有多久（ns）。返回 1 表示这个沿采到的是旧值
    function automatic bit late(input real age);
        if (age >= window) return 1'b0;
        coin_s = step(coin_s);
        return coin_s[16];
    endfunction

    function automatic int unsigned rnd();
        rnd_s = step(rnd_s);
        return rnd_s;
    endfunction

    // 0 到 span 之间的随机时间（ns），精确到皮秒
    function automatic real rnd_ns(input real span);
        return 0.001 * (rnd() % int'(span * 1000.0));
    endfunction

    // 每个测试台一开始调用一次：读 +seed=、+window=、+late=，报告模型有没有打开
    function automatic void init();
        int seed = 1;
        void'($value$plusargs("seed=%d", seed));
        void'($value$plusargs("window=%f", window));
        void'($value$plusargs("late=%f", late0));
        coin_s = 32'h9E37_79B9 * (seed + 2);
        rnd_s  = 32'h85EB_CA6B * (seed + 2);
`ifdef CDC_SIM
        $display("亚稳态模型：开，窗口 %0.1f ns，种子 %0d", window, seed);
`else
        $display("亚稳态模型：关");
`endif
    endfunction
endpackage
