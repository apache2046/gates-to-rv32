// 参考答案：看门狗。规格见 ex/wdt.sv 的开头。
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
    logic [4:0]  hold;                       // bite 还要保持几个周期，0 = 没有在复位

    logic kick, start;
    assign start = wr && (a == 2'd0) && pwdata[0] && !running && (hold == 5'd0);
    assign kick  = wr && (a == 2'd2) && (pwdata == KEY) && running;

    always_ff @(posedge clk) begin
        if (rst) begin
            running <= 1'b0;
            load    <= 32'd0;
            count   <= 32'd0;
            hold    <= 5'd0;
        end else begin
            if (wr && a == 2'd1 && !running) load <= pwdata;       // 走起来以后就改不了
            if (start) begin
                running <= 1'b1;
                count   <= load;
            end else if (kick) begin              // 写在判断 0 的前面：撞在一起算喂到了
                count   <= load;
            end else if (running && count == 32'd0) begin
                running <= 1'b0;
                hold    <= 5'd16;
            end else if (running) begin
                count   <= count - 32'd1;
            end
            if (hold != 5'd0) hold <= hold - 5'd1;
        end
    end
    assign bite = (hold != 5'd0);

    always_comb begin
        case (a)
            2'd0:    prdata = {31'd0, running};
            2'd1:    prdata = load;
            2'd3:    prdata = count;
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:4], paddr[1:0]};
endmodule
