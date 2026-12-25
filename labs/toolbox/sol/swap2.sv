// 两进两出的“对调开关”。swap = 0 时直通（x0 = a，x1 = b），swap = 1 时对调（x0 = b，x1 = a）
module swap2 (
    input  logic a,
    input  logic b,
    input  logic swap,
    output logic x0,
    output logic x1
);
    mux2 u0 (.a(a), .b(b), .sel(swap), .y(x0));
    mux2 u1 (.a(b), .b(a), .sel(swap), .y(x1));    // 同一种元件，两个数据输入反着接
endmodule
