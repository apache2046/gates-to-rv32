// 只在仿真里起作用（编译时加 -DCDC_SIM）。
// 普通的仿真里，触发器总是采到一个确定的值。真实的电路里，输入如果在时钟沿之前很近的地方才变，
// 这个周期采到的是旧值还是新值，谁也说不准。这个包替 sync2 的第一级“抛硬币”，把这种说不准加回仿真里。
package cdc_sim;
    real         window = 1.0;           // 多近算“很近”（ns）。1 ns 偏保守：亚稳态的窗口，加上各位连线长短的差别
    int unsigned rng    = 32'h2545_F491;

    function automatic bit coin();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng[16];
    endfunction

    // age：输入最近一次变化到现在过了多久（ns）。返回 1 表示采到的还是旧值
    function automatic bit late(input real age);
        if (age >= window) return 1'b0;
        return coin();
    endfunction
endpackage
