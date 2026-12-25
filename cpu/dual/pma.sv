// 哪段地址上是什么。真实的芯片里这张表也是写死的，手册里叫 PMA（physical memory attributes）
module pma #(
    parameter logic [31:0] RAM_BASE  = 32'h0000_0000,
    parameter logic [31:0] RAM_BYTES = 32'h0001_0000
) (
    input  logic [31:0] addr,
    output logic        ram,           // 普通内存：读几次、提前读，都没有副作用
    output logic        device         // 设备寄存器：读一次就是一次。两个都是 0：这里什么都没有
);
    assign ram    = (addr - RAM_BASE) < RAM_BYTES;
    assign device = (addr[31:12] == 20'h0010_0)           // 关机口
                 || (addr[31:16] == 16'h0200)             // CLINT：定时器和软件中断
                 || (addr[31:22] == 10'b0000_1100_00)     // PLIC：外部中断
                 || (addr[31:8]  == 24'h10_0000);         // 串口
endmodule
