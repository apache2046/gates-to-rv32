// 一次减法：把请求抄两份，从 ptr 那一位借位，借到第一个请求为止；借位从高的一份绕回低的一份。
module rr8 (
    input  logic [7:0] req,
    input  logic [2:0] ptr,
    output logic [7:0] gnt
);
    logic [15:0] two, hot;
    assign two = {req, req};
    assign hot = two & ~(two - {8'd0, 8'd1 << ptr});
    assign gnt = hot[15:8] | hot[7:0];
endmodule
