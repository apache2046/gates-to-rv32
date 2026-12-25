// 两档速度的计数器：mode 为 0 时每个周期加 1，为 1 时加 2。set 为 1 的周期把 fast 存进 mode
module xopt (
    input  logic       clk,
    input  logic       rst,
    input  logic       set,
    input  logic       fast,
    output logic [3:0] q
);
    logic mode;

    always_ff @(posedge clk) begin
        if (set) mode <= fast;

        if (rst)       q <= 4'd0;
        else if (mode) q <= q + 4'd2;
        else           q <= q + 4'd1;
    end
endmodule
