// 会乱序回答的部件：四个格子，每笔请求算平方，耗时由数据决定，谁先算完谁先出来，靠 id 认领
module ooo (
    input  logic       clk,
    input  logic       rst,
    input  logic       req_valid,
    output logic       req_ready,
    input  logic [1:0] req_id,                  // 同一个 id 回答之前，不许再用它提问
    input  logic [7:0] req_data,
    output logic       rsp_valid,
    output logic [1:0] rsp_id,
    output logic [7:0] rsp_data
);
    logic [3:0] busy, done, pick;
    logic [2:0] left [4];                       // 每个格子还要等几个周期
    logic [7:0] val  [4];

    always_comb begin
        for (int i = 0; i < 4; i++) done[i] = busy[i] && (left[i] == 3'd0);
        pick = done & ~(done - 4'd1);           // 几个同时算完，编号小的先走
    end

    assign req_ready = !busy[req_id];
    assign rsp_valid = (done != 4'd0);
    always_comb begin
        rsp_id = 2'd0;
        for (int i = 0; i < 4; i++) if (pick[i]) rsp_id = rsp_id | 2'(i);
    end
    assign rsp_data = val[rsp_id];

    always_ff @(posedge clk) begin
        if (rst) busy <= 4'd0;
        else begin
            busy <= busy & ~pick;
            if (req_valid && req_ready) busy[req_id] <= 1'b1;
        end
        for (int i = 0; i < 4; i++) if (left[i] != 3'd0) left[i] <= left[i] - 3'd1;
        if (req_valid && req_ready) begin
            left[req_id] <= req_data[2:0];
            val[req_id]  <= 8'(req_data * req_data);
        end
    end
endmodule
