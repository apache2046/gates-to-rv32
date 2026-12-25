// 练习 swap2：两进两出的“对调开关”。swap = 0 时直通（x0 = a，x1 = b），swap = 1 时对调（x0 = b，x1 = a）
module swap2 (
    input  logic a,
    input  logic b,
    input  logic swap,
    output logic x0,
    output logic x1
);
    // 用两个 mux2 搭出来，不写 assign。第一个已经放好，但接错了一根线；第二个还没有
    mux2 u0 (.a(a), .b(a), .sel(swap), .y(x0));
endmodule
