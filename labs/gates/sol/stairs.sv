// 三个开关一盏灯：拨到 1 的开关有奇数个，灯就亮
module stairs (
    input  logic s1,
    input  logic s2,
    input  logic s3,
    output logic lamp
);
    assign lamp = s1 ^ s2 ^ s3;
endmodule
