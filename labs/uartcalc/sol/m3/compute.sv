// 里程碑 3：算一道题。加减当场出结果，乘除交给一位一位算的零件，各要十几个周期。
module compute (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  calc_pkg::job_t    in_job,
    output logic              out_valid,
    input  logic              out_ready,
    output calc_pkg::result_t out_result
);
    typedef enum logic [1:0] {IDLE, WAIT_MUL, WAIT_DIV, HOLD} state_t;

    state_t      state;
    logic        take, start_mul, start_div, mul_done, div_done;
    logic [31:0] product;
    logic [15:0] quotient;
    logic        less;
    logic        unused_mul_busy, unused_div_busy;      // 等 done 就够了
    logic [15:0] unused_rem;                            // 不要余数

    assign in_ready  = (state == IDLE);
    assign out_valid = (state == HOLD);
    assign take      = in_valid && in_ready;
    assign less      = (in_job.a < in_job.b);

    assign start_mul = take && in_job.status == calc_pkg::OK && in_job.op == calc_pkg::OP_MUL;
    assign start_div = take && in_job.status == calc_pkg::OK && in_job.op == calc_pkg::OP_DIV;

    mulseq #(.N(16)) u_mul (
        .clk, .rst, .start(start_mul), .a(in_job.a), .b(in_job.b),
        .busy(unused_mul_busy), .done(mul_done), .p(product)
    );
    divseq #(.N(16)) u_div (
        .clk, .rst, .start(start_div), .a(in_job.a), .b(in_job.b),
        .busy(unused_div_busy), .done(div_done), .q(quotient), .r(unused_rem)
    );

    always_ff @(posedge clk) begin
        if (rst) begin
            state      <= IDLE;
            out_result <= '0;
        end else begin
            case (state)
                IDLE: if (in_valid) begin
                    state             <= HOLD;
                    out_result.status <= in_job.status;
                    out_result.neg    <= 1'b0;
                    out_result.mag    <= 32'(in_job.a) + 32'(in_job.b);
                    if (in_job.op == calc_pkg::OP_SUB) begin        // 大的减小的，负号另外记
                        out_result.neg <= less;
                        out_result.mag <= less ? 32'(in_job.b - in_job.a) : 32'(in_job.a - in_job.b);
                    end
                    if (start_mul) state <= WAIT_MUL;
                    if (start_div) state <= WAIT_DIV;
                end
                WAIT_MUL: if (mul_done) begin
                    out_result.mag <= product;
                    state          <= HOLD;
                end
                WAIT_DIV: if (div_done) begin
                    out_result.mag <= 32'(quotient);
                    state          <= HOLD;
                end
                HOLD:    if (out_ready) state <= IDLE;
                default: state <= IDLE;
            endcase
        end
    end
endmodule
