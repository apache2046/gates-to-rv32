// 双口 RAM 的另一种写法：和参考答案只差一处，撞上时没有说“读到什么都行”
module sdpram #(
    parameter int W = 8,
    parameter int D = 256
) (
    input  logic                 clk,
    input  logic                 we,
    input  logic [$clog2(D)-1:0] waddr,
    input  logic [W-1:0]         wdata,
    input  logic                 re,
    input  logic [$clog2(D)-1:0] raddr,
    output logic [W-1:0]         rdata
);
    logic [W-1:0] mem [D];
    logic [W-1:0] ram_q, new_q;
    logic         hit, hit_q;

    assign hit = we && (waddr == raddr);

    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        if (re) ram_q <= mem[raddr];
    end

    always_ff @(posedge clk) begin
        if (re) begin
            hit_q <= hit;
            new_q <= wdata;
        end
    end

    assign rdata = hit_q ? new_q : ram_q;
endmodule
