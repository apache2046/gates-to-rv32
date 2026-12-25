// 最简单的互连：一个主设备，三个从设备，每次访问当个周期就完成，没有握手。
//   0x0000_0000 起 4 KiB   RAM（存程序和数据）
//   0x1000_0000            一个 8 位输出寄存器（LED）
//   0x2000_0000            一个自由走的计数器，只读
// 不归任何人的地址：读出 0，bad = 1。
module decode (
    input  logic        clk,
    input  logic        rst,
    input  logic [31:0] addr,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,           // 全 0 = 读
    output logic [31:0] rdata,
    output logic        bad,             // 这个地址没有人认领
    output logic [7:0]  led
);
    // ── 译码：看地址的高位，决定归谁 ──
    logic sel_ram, sel_led, sel_cnt;
    assign sel_ram = (addr[31:12] == 20'h00000);
    assign sel_led = (addr[31:12] == 20'h10000);
    assign sel_cnt = (addr[31:12] == 20'h20000);
    assign bad     = !(sel_ram || sel_led || sel_cnt);

    // ── 三个从设备。写使能都要和自己的 sel 相与：同一根 wstrb 接着所有人 ──
    logic [31:0] mem [0:1023];
    logic [31:0] cnt, wide;
    assign wide = mem[addr[11:2]];
    always_ff @(posedge clk) begin
        for (int i = 0; i < 4; i++)
            if (sel_ram && wstrb[i]) mem[addr[11:2]][8*i +: 8] <= wdata[8*i +: 8];
        if (rst)                       led <= 8'd0;
        else if (sel_led && wstrb[0])  led <= wdata[7:0];
        cnt <= rst ? 32'd0 : cnt + 32'd1;
    end

    // ── 读：谁被选中，就把谁的数据交出去 ──
    always_comb begin
        if      (sel_ram) rdata = wide;
        else if (sel_led) rdata = {24'd0, led};
        else if (sel_cnt) rdata = cnt;
        else              rdata = 32'd0;
    end

    logic unused;
    assign unused = &{1'b0, addr[1:0]};
endmodule
