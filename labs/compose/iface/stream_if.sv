// 一捆握手线：valid、ready、data 总是一起走，方向也总是这三种。在这里说一次，别处就不用再说。
interface stream_if #(
    parameter int W = 8
);
    logic         valid;
    logic         ready;
    logic [W-1:0] data;

    modport src (output valid, output data, input  ready);      // 送数的一方看到的方向
    modport dst (input  valid, input  data, output ready);      // 收数的一方看到的方向
endinterface
