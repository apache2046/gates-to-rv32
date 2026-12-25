// decode 的下一版：RAM 换成同步读的（能映射成块 RAM），数据晚一个周期出来。
// 所有从设备都统一成“这个周期给地址，下个周期看数据”，于是选择信号也要陪着晚一个周期。
module decode_sync (
    input  logic        clk,
    input  logic        rst,
    input  logic [31:0] addr,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    output logic [31:0] rdata,           // 上个周期那个地址的数据
    output logic        bad,
    output logic [7:0]  led
);
    logic sel_ram, sel_led, sel_cnt;
    assign sel_ram = (addr[31:12] == 20'h00000);
    assign sel_led = (addr[31:12] == 20'h10000);
    assign sel_cnt = (addr[31:12] == 20'h20000);

    logic [31:0] mem [0:1023];
    logic [31:0] ram_q, cnt, cnt_q;
    always_ff @(posedge clk) begin
        for (int i = 0; i < 4; i++)
            if (sel_ram && wstrb[i]) mem[addr[11:2]][8*i +: 8] <= wdata[8*i +: 8];
        ram_q <= mem[addr[11:2]];        // 同步读：下个周期才看得到
        if (rst)                       led <= 8'd0;
        else if (sel_led && wstrb[0])  led <= wdata[7:0];
        cnt   <= rst ? 32'd0 : cnt + 32'd1;
        cnt_q <= cnt;
    end

    // 数据晚一个周期，选择信号也晚一个周期
    logic was_ram, was_led, was_cnt;
    always_ff @(posedge clk) {was_ram, was_led, was_cnt} <= {sel_ram, sel_led, sel_cnt};

    always_comb begin
        if      (was_ram) rdata = ram_q;
        else if (was_led) rdata = {24'd0, led};
        else if (was_cnt) rdata = cnt_q;
        else              rdata = 32'd0;
    end
    assign bad = !(was_ram || was_led || was_cnt);

    logic unused;
    assign unused = &{1'b0, addr[1:0]};
endmodule
