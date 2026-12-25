// 有错的 tmr，错误 2：由 tmr.sv 改了一处得到。错在哪里，先自己找。
// 倒计时器：一个最小的“带寄存器的外设”。软件通过总线读写 5 个寄存器来指挥它。
//
//   地址   名字     访问        复位值        含义
//   0x00   CTRL     读写        0             [0] EN 开始计数  [1] LOOP 数完自动重来  [2] IE 数完时请求中断
//   0x04   LOAD     读写        0x0000_00FF   [15:0] 从几开始往下数
//   0x08   COUNT    只读        0             [15:0] 现在数到几
//   0x0C   STATUS   写 1 清零   0             [0] DONE 数到过 0
//   0x10   ID       只读        0x544D_5201   固定不变（“TMR”三个字母和版本号 1）
//
// EN 从 0 写成 1 的那一刻，COUNT 从 LOAD 装入，之后每个周期减 1。数到 0 的那个周期 DONE 置 1；
// LOOP 为 1 就重新装入，否则 EN 自己回到 0。没有定义的地址：读出 0，写入不起作用。
module tmr (
    input  logic        clk,
    input  logic        rst,
    // 请求：req_valid 和 req_ready 同时为 1 的那个周期被接受
    input  logic        req_valid,
    output logic        req_ready,
    input  logic        req_write,                // 1 = 写，0 = 读
    input  logic [4:0]  req_addr,
    input  logic [31:0] req_wdata,
    // 应答：接受之后的下一个周期 rsp_valid 为 1，读和写都有应答
    output logic        rsp_valid,
    output logic [31:0] rsp_rdata,
    output logic        irq
);
    localparam logic [31:0] ID = 32'h544D_5201;

    logic        en, loop, ie, done;
    logic [15:0] load, count;
    logic        fire, wr, hit_zero;
    logic [2:0]  sel;                             // 第几个寄存器

    assign req_ready = !rsp_valid;                // 正在应答的这个周期不接新的请求
    assign fire      = req_valid && req_ready;
    assign wr        = fire && req_write;
    assign sel       = req_addr[4:2];
    assign hit_zero  = en && (count == 16'd0);

    always_ff @(posedge clk) begin
        if (rst) begin
            en    <= 1'b0;
            loop  <= 1'b0;
            ie    <= 1'b0;
            load  <= 16'h00FF;
            count <= 16'd0;
            done  <= 1'b0;
        end else begin
            // 计数
            if (hit_zero) begin
                if (loop) count <= load;
                else      en    <= 1'b0;
            end else if (en) begin
                count <= count - 16'd1;
            end
            // 软件写寄存器（写在后面：和计数同一个周期发生时，软件说了算）
            if (wr && sel == 3'd0) begin
                en   <= req_wdata[0];
                loop <= req_wdata[1];
                ie   <= req_wdata[2];
                if (req_wdata[0] && !en) count <= load;
            end
            if (wr && sel == 3'd1) load <= {load[15:8], req_wdata[7:0]};
            // DONE：硬件置 1，软件写 1 清零；同一个周期又置又清，置 1 优先，事件不能丢
            if (hit_zero)                                 done <= 1'b1;
            else if (wr && sel == 3'd3 && req_wdata[0])   done <= 1'b0;
        end
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            rsp_valid <= 1'b0;
            rsp_rdata <= 32'd0;
        end else begin
            rsp_valid <= fire;
            rsp_rdata <= 32'd0;
            if (fire && !req_write) begin
                case (sel)
                    3'd0:    rsp_rdata <= {29'd0, ie, loop, en};
                    3'd1:    rsp_rdata <= {16'd0, load};
                    3'd2:    rsp_rdata <= {16'd0, count};
                    3'd3:    rsp_rdata <= {31'd0, done};
                    3'd4:    rsp_rdata <= ID;
                    default: rsp_rdata <= 32'd0;
                endcase
            end
        end
    end

    assign irq = done && ie;

    // 地址的最低两位用不上（寄存器都是整字访问），写数据的高 16 位也没有寄存器收。
    // 接到一根没人读的线上，等于告诉静态检查工具：是故意不用的
    logic unused;
    assign unused = &{1'b0, req_addr[1:0], req_wdata[31:16]};
endmodule
