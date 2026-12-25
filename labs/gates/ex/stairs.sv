// 练习 stairs：三层楼的楼道，每层一个开关，共用一盏灯。
// 三个开关都在 0 时灯是灭的；任何一个开关拨动一下，灯的亮灭就要跟着变一次
module stairs (
    input  logic s1,
    input  logic s2,
    input  logic s3,
    output logic lamp
);
    assign lamp = s1 | s2 | s3;    // 这样写不对：灯已经亮着的时候，再拨一个开关，灯不会变
endmodule
