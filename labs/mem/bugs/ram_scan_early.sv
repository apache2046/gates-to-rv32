// 把一块 RAM 从头到尾读一遍，求全部单元的和
module ram_scan #(
    parameter  int DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          start,
    output logic [AW-1:0] raddr,
    input  logic [7:0]    rdata,
    output logic          done,
    output logic [15:0]   sum
);
    logic busy;

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b0;
            done <= 1'b0;
        end else begin
            done <= 1'b0;
            if (start) begin
                busy  <= 1'b1;
                raddr <= '0;
                sum   <= '0;
            end else if (busy) begin
                raddr <= raddr + 1'b1;
                sum   <= sum + 16'(rdata);         // 给出地址的同时就把数据加进去
                if (raddr == AW'(DEPTH - 1)) begin
                    busy <= 1'b0;
                    done <= 1'b1;
                end
            end
        end
    end
endmodule
