// 同样的四级流水，换成全局停顿：只要有一级没做完，所有的级都停在原地。
module pipe_stall #(
    parameter int W = 8
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  logic [W-1:0]      in_data,
    input  logic [3:0][2:0]   in_need,
    output logic              out_valid,
    output logic [W-1:0]      out_data,
    output logic [3:0]        busy,
    output logic [3:0][W-1:0] what
);
    logic [W-1:0]    data [4];
    logic [3:0][2:0] need [4];
    logic [2:0]      cnt  [4];              // 这件东西在这一级已经待了几个周期
    logic [3:0]      waiting;               // 有东西，而且还没做完
    logic            stall;

    always_comb begin
        for (int k = 0; k < 4; k++) begin
            waiting[k] = busy[k] && (cnt[k] + 3'd1 < need[k][k]);
            what[k]    = data[k];
        end
    end
    assign stall     = (waiting != 4'b0000);
    assign in_ready  = !stall;
    assign out_valid = busy[3] && !stall;
    assign out_data  = data[3];

    always_ff @(posedge clk) begin
        if (rst)         busy <= 4'b0000;
        else if (!stall) busy <= {busy[2:0], in_valid};
        for (int k = 0; k < 4; k++) begin
            if (!stall)          cnt[k] <= 3'd0;
            else if (waiting[k]) cnt[k] <= cnt[k] + 3'd1;
        end
        if (!stall) begin                   // 一起走，或者一起不走
            data[0] <= in_data;
            need[0] <= in_need;
            for (int k = 1; k < 4; k++) begin
                data[k] <= data[k-1];
                need[k] <= need[k-1];
            end
        end
    end
endmodule
