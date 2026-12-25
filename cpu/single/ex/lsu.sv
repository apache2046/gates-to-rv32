// 练习：访存对齐。现在它只会读写整个字，请补上字节和半字
module lsu (
    input  logic [1:0]  offset,        // 地址的低两位：要的字节在这个字里的位置
    input  logic [2:0]  funct3,        // 000 字节，001 半字，010 字；最高位为 1 表示无符号
    // 存数
    input  logic        we,
    input  logic [31:0] store_data,    // rs2 的值
    output logic [3:0]  wstrb,         // 写这个字里的哪几个字节
    output logic [31:0] wdata,
    // 取数
    input  logic [31:0] rdata,         // 存储器给出的整个字
    output logic [31:0] load_data      // 扩展到 32 位之后的结果
);
    // 存数：sb 只写 1 个字节，sh 只写 2 个字节，写在 offset 指的位置
    assign wdata = store_data;
    assign wstrb = we ? 4'b1111 : 4'b0000;

    // 取数：lb、lh 高位补符号位，lbu、lhu 高位补 0
    assign load_data = rdata;
endmodule
