// x 除以 5 的余数，x 有 16 位
// 这一份是对的，但太大。想一想：16 除以 5 余几？4 除以 5 余几？
module rem5 (
    input  logic [15:0] x,
    output logic [2:0]  r
);
    assign r = 3'(x % 16'd5);
endmodule
