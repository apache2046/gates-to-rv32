// 温度是有符号的，门限是无符号的
module alarm_bad (
    input  logic signed [7:0] temp,
    input  logic        [7:0] limit,
    output logic              hot
);
    assign hot = temp > limit;
endmodule
