// 三道题的最小深度
module depth (
    output logic [15:0] a,
    output logic [15:0] b,
    output logic [15:0] c
);
    assign a = 16'd33;      // 来 48 个的工夫收走 16 个，剩 32；第一个数来的那个周期取不走，再加 1
    assign b = 16'd49;      // 最坏是两段 60 个背靠背：120 − 120 × 3/5 = 48，再加 1
    assign c = 16'd6;       // 信号在路上 4 个周期，已经发出、还在路上的又有 2 个
endmodule
