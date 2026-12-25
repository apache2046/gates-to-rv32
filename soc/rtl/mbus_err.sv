// 默认从设备：没有人认领的地址都归它。它照规矩把访问走完，只是每一拍响应都带着 r_err = 1，
// 这样发起访问的主设备能知道地址错了，而不是永远等下去。
module mbus_err (
    input  logic           clk,
    input  logic           rst,
    input  mbus_pkg::req_t req,
    output mbus_pkg::rsp_t rsp
);
    typedef enum logic [1:0] {IDLE, WDATA, RESP} state_t;
    state_t     state;
    logic [7:0] left;                       // 这一拍之后还有几拍响应

    always_comb begin
        rsp         = '0;                   // r_data 固定给 0
        rsp.a_ready = (state == IDLE);
        rsp.w_ready = (state == WDATA);     // 写数据收下，丢掉
        rsp.r_valid = (state == RESP);
        rsp.r_err   = (state == RESP);
        rsp.r_last  = (state == RESP) && (left == 8'd0);
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            left  <= 8'd0;
        end else begin
            case (state)
                IDLE: if (req.a_valid) begin
                    if (req.a_write) state <= WDATA;
                    else             state <= RESP;
                    left <= req.a_write ? 8'd0 : req.a_len;
                end
                WDATA: if (req.w_valid && req.w_last) state <= RESP;
                RESP: if (req.r_ready) begin
                    if (left == 8'd0) state <= IDLE;
                    else              left  <= left - 8'd1;
                end
                default: state <= IDLE;
            endcase
        end
    end

    logic unused;
    assign unused = &{1'b0, req.a_addr, req.w_data, req.w_strb};
endmodule
