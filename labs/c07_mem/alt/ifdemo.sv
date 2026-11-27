// interface 的小例子：把 valid / ready / data 这一捆线打成一个包，模块之间只连一个东西。
interface stream_if;
    logic       valid;
    logic       ready;
    logic [7:0] data;
    modport src (output valid, output data, input  ready);     // 发送方看到的方向
    modport dst (input  valid, input  data, output ready);     // 接收方看到的方向
endinterface

// 发送方：从 1 开始数数，对方收下一个就换下一个
module producer (
    input logic clk,
    input logic rst,
    stream_if.src out
);
    logic [7:0] n;
    always_ff @(posedge clk) begin
        if (rst)                        n <= 8'd1;
        else if (out.valid && out.ready) n <= n + 8'd1;
    end
    assign out.valid = 1'b1;
    assign out.data  = n;
endmodule

// 接收方：隔一拍收一个，把收到的数加起来
module consumer (
    input  logic        clk,
    input  logic        rst,
    stream_if.dst       in,
    output logic [15:0] sum
);
    logic busy;
    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            sum  <= '0;
        end else begin
            busy <= !busy;
            if (in.valid && in.ready) sum <= sum + 16'(in.data);
        end
    end
    assign in.ready = !busy;
endmodule

module ifdemo (
    input  logic        clk,
    input  logic        rst,
    output logic [15:0] sum
);
    stream_if link ();                                          // 一捆线，只例化一次
    producer u_src (.clk(clk), .rst(rst), .out(link));
    consumer u_dst (.clk(clk), .rst(rst), .in(link), .sum(sum));
endmodule
