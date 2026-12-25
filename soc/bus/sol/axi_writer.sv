// 一次一个 burst：PLAN 算好这一次的地址和拍数，SEND 把地址和数据同时举出去，等到 B 再做下一个
module axi_writer #(
    parameter int MAXB = 16
) (
    input  logic        clk,
    input  logic        rst,
    // 命令：把后面从数据口来的 words 个字，写到 addr 开始的地方
    input  logic        start,
    input  logic [31:0] addr,          // 按字对齐
    input  logic [15:0] words,         // 至少 1
    output logic        busy,          // 直到最后一个写响应回来才放下
    output logic        error,         // 这条命令里有一次响应报过错
    // 数据从这里来
    input  logic        valid,
    output logic        ready,
    input  logic [31:0] data,
    // 写地址
    output logic        awvalid,
    input  logic        awready,
    output logic [31:0] awaddr,
    output logic [7:0]  awlen,
    output logic [2:0]  awsize,
    output logic [1:0]  awburst,
    // 写数据
    output logic        wvalid,
    input  logic        wready,
    output logic [31:0] wdata,
    output logic [3:0]  wstrb,
    output logic        wlast,
    // 写响应
    input  logic        bvalid,
    output logic        bready,
    input  logic [1:0]  bresp
);
    typedef enum logic [1:0] {IDLE, PLAN, SEND} state_t;
    state_t      state;
    logic [31:0] next;                 // 下一个字写到哪里
    logic [15:0] left;                 // 还有几个字没有送出去
    logic [15:0] n, room;              // 这一次取几拍
    logic [15:0] beat;                 // 这一次还剩几拍没有送

    assign room = 16'd1024 - {6'd0, next[11:2]};
    always_comb begin
        n = left;
        if (n > 16'(MAXB)) n = 16'(MAXB);
        if (n > room)      n = room;
    end

    assign busy    = (state != IDLE);
    assign awsize  = 3'b010;
    assign awburst = 2'b01;

    // 数据直接从数据口接到总线上：两边都是 valid / ready，规矩一样。地址收下没有，它不看
    assign wvalid = (beat != 16'd0) && valid;
    assign ready  = (beat != 16'd0) && wready;
    assign wdata  = data;
    assign wstrb  = 4'hf;
    assign wlast  = (beat == 16'd1);
    assign bready = (state == SEND);

    always_ff @(posedge clk) begin
        if (rst) begin
            state   <= IDLE;
            error   <= 1'b0;
            next    <= 32'd0;
            left    <= 16'd0;
            beat    <= 16'd0;
            awvalid <= 1'b0;
            awaddr  <= 32'd0;
            awlen   <= 8'd0;
        end else begin
            case (state)
                IDLE: if (start) begin
                    next  <= addr;
                    left  <= words;
                    error <= 1'b0;
                    state <= PLAN;
                end
                PLAN: begin                   // 送数据的时候 next、left 都在变，先存一份
                    awvalid <= 1'b1;
                    awaddr  <= next;
                    awlen   <= 8'(n - 16'd1);
                    beat    <= n;
                    state   <= SEND;
                end
                default: begin                // SEND：地址和数据各送各的
                    if (awready) awvalid <= 1'b0;
                    if (wvalid && wready) begin
                        beat <= beat - 16'd1;
                        next <= next + 32'd4;
                        left <= left - 16'd1;
                    end
                    if (bvalid) begin         // B 来了：地址和数据一定都收下了
                        error <= error || bresp[1];
                        if (left == 16'd0) state <= IDLE;
                        else               state <= PLAN;
                    end
                end
            endcase
        end
    end

    logic unused;
    assign unused = bresp[0];
endmodule
