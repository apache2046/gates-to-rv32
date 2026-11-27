// 只在仿真里起作用（编译时加 -DCDC_SIM，也就是 make … META=1）。
// 普通的 RTL 仿真里，触发器总是“该采到哪个值就采到哪个值”。
// 真实电路里，输入如果在时钟沿之前很近的地方才变，这一拍采到旧值还是新值是说不准的。
// 这个包给同步器的第一级提供判断：输入是在 window 纳秒以内变的，就抛一次硬币。
package cdc_sim;
    real         window = 1.0;              // “很近”有多近（ns）。亚稳态的窗口加上各位连线延迟的差别，1 ns 是偏保守的估计
    int unsigned rng    = 32'h2545_F491;

    function automatic bit coin();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng[16];
    endfunction

    // age：输入最近一次变化到现在过了多久（ns）。返回 1 表示这一拍采到的是旧值
    function automatic bit late(input real age);
        if (age >= window) return 1'b0;
        return coin();
    endfunction

    // 测试台用：换随机种子，改窗口宽度。写成 ok = cdc_sim::setup(seed, 1.0);
    function automatic bit setup(input int unsigned seed, input real w);
        rng    = 32'h9E37_79B9 * (seed + 1);
        window = w;
        return 1'b1;
    endfunction
endpackage
