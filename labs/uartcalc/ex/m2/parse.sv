// 里程碑 2：把一个一个的字符读成一道题。看到 = 就交出一道；空的算式不交。
// job_t 和 status_t 在 calc_pkg.sv 里。status 不是 OK 的时候，op、a、b 是什么都行。
module parse (
    input  logic           clk,
    input  logic           rst,
    // 字符
    input  logic           in_valid,
    output logic           in_ready,
    input  logic [7:0]     in_char,
    input  logic           in_bad,          // 这个字符之前，有一个字节没有收好
    // 题目
    output logic           out_valid,
    input  logic           out_ready,
    output calc_pkg::job_t out_job
);
    assign in_ready  = 1'b1;                // 换成你的电路
    assign out_valid = 1'b0;
    assign out_job   = '0;
endmodule
