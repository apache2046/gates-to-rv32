// 练习：近满标志。上游离得远，stop 要走 LAT 个周期才到得了它那里。
//   · stop 在第 t 个周期变成 1，上游从第 t + LAT 个周期起才停手，这中间每个周期都可能再来一个
//   · 来了的数必须收下：没有 ready，溢出就是丢数据
//   · 不许太保守：下游一直不收的时候，16 格最终要全部用上
// 现在等到满了才喊停，太晚了。
module afull #(
    parameter int DEPTH = 16,
    parameter int LAT   = 3
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,             // 来了就得收
    input  logic [7:0] in_data,
    output logic       stop,                 // 告诉上游：别再发了
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data
);
    logic [$clog2(DEPTH+1)-1:0] count;       // 里面有几个

    fifo_cnt #(.WIDTH(8), .DEPTH(DEPTH)) u_fifo (
        .clk(clk), .rst(rst), .in_valid(in_valid), .in_ready(), .in_data(in_data),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data), .count(count)
    );

    assign stop = (int'(count) == DEPTH);
endmodule
