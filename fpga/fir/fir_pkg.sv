// 三种滤波器共用的东西：十六个系数，一个抽头的乘积，最后的舍入
package fir_pkg;
    // Q1.15，一格是 1/32768。中间大两头小，左右对称，全部加起来正好是 1。由 model.py 算出来，make check 会核对
    localparam logic [255:0] COEF = {16'd39,   16'd345,  16'd910,  16'd1648, 16'd2448, 16'd3186, 16'd3751, 16'd4057,
                                     16'd4057, 16'd3751, 16'd3186, 16'd2448, 16'd1648, 16'd910,  16'd345,  16'd39};

    // 第 k 个抽头：样本 × 系数。两边各有 15 位小数，乘积有 30 位，一位也不丢
    function automatic logic signed [31:0] tap(input logic signed [15:0] x, input int k);
        tap = 32'(x) * 32'($signed(COEF[16 * k +: 16]));
    endfunction

    // 全部加完才舍入，只舍入一次：加半格，再丢掉低 15 位
    function automatic logic signed [15:0] round(input logic signed [31:0] s);
        round = 16'((s + 32'sd16384) >>> 15);
    endfunction
endpackage
