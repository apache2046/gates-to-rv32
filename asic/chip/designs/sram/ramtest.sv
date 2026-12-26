// SRAM 上电自检：两块 512 × 32 的 RAM，正好是 4 KB 的 cache 要的那种。
// 每个地址写进一个和地址有关的数，全读一遍；再写反码，再读一遍。全对，ok 才是 1。
// 和地址有关很要紧：要是每个地址都写同一个数，地址线断了一根也查不出来。
module ramtest #(
    parameter int N     = 2,
    parameter int DEPTH = 512
) (
    input  logic clk, rst,
    output logic done, ok
);
    localparam int AW = $clog2(DEPTH);

    logic          last;
    logic [1:0]    pass;                                  // 0 写，1 读，2 写反码，3 读反码
    logic [AW-1:0] addr, addr_q;
    logic          check, inv_q, fail;                    // 送进去的地址，数据下个周期才出来，所以比的时候都要晚一拍
    logic [N-1:0]  bad;

    for (genvar k = 0; k < N; k++) begin : g_ram
        logic [31:0] rdata, want, wdata;
        assign wdata = {~addr[7:0], addr[7:0], 8'(addr >> 1), 3'(k), 5'(addr >> 4)} ^ {32{pass[1]}};
        assign want  = {~addr_q[7:0], addr_q[7:0], 8'(addr_q >> 1), 3'(k), 5'(addr_q >> 4)} ^ {32{inv_q}};
        ram #(.DEPTH(DEPTH), .WIDTH(32), .LANE(8)) u_ram (
            .clk, .raddr(addr), .rdata, .we({4{!pass[0] && !last && !rst}}), .waddr(addr), .wdata
        );
        assign bad[k] = rdata != want;
    end

    always_ff @(posedge clk)
        if (rst) begin
            {last, pass, addr} <= '0;
            {addr_q, inv_q, check, fail, done} <= '0;
        end else begin
            if (!last) {last, pass, addr} <= {last, pass, addr} + 1'b1;
            addr_q <= addr;
            inv_q  <= pass[1];
            check  <= pass[0] && !last;
            if (check && bad != 0) fail <= 1'b1;
            done   <= last;
        end
    assign ok = done && !fail;
endmodule
