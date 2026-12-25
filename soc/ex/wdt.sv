// 练习：看门狗。软件要按时来“喂”它；程序跑飞了、死循环了，没有人喂，它就把整个系统复位。
//   0x00  CTRL   写第 0 位 = 1：开始。一旦开始，软件就关不掉，直到复位。读：第 0 位 = 正在走
//   0x04  LOAD   多少个周期没有人喂就动手。只有没开始的时候才写得进去
//   0x08  KICK   写 0x0000_5afe：计数器回到 LOAD。写别的值，不起作用
//   0x0c  COUNT  还剩几个周期，只读
// 计数器在写 CTRL 的那个沿装入 LOAD，以后每个周期减 1。减到 0 的那个周期还没有人喂，下个周期起 bite = 1，保持 16 个周期，
// 然后回到“没有开始”的样子。喂狗和减到 0 撞在同一个周期：算喂到了。寄存器只认整字的写。
module wdt (
    input  logic        clk,
    input  logic        rst,
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    output logic        bite                 // 1 = 复位整个系统
);
    localparam logic [31:0] KEY = 32'h0000_5afe;

    logic       wr;
    logic [1:0] a;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign a       = paddr[3:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);

    logic        running;
    logic [31:0] load, count;

    // 在这里写：LOAD 什么时候能改，计数器什么时候装入、什么时候减，bite 怎样保持 16 个周期
    always_ff @(posedge clk) begin
        if (rst) begin
            running <= 1'b0;
            load    <= 32'd0;
            count   <= 32'd0;
        end else if (wr && a == 2'd0) begin
            running <= pwdata[0];
        end
    end
    assign bite = 1'b0;

    always_comb begin
        case (a)
            2'd0:    prdata = {31'd0, running};
            2'd1:    prdata = load;
            2'd3:    prdata = count;
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:4], paddr[1:0], KEY, pwdata};
endmodule
