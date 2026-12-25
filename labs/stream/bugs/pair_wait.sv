// 一对守规矩的上游和下游，中间只有三根线：valid、ready、data

// 上游：want 为 1 表示又有一个新数要送。送的数是 01、02、03 ……
module sender #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             want,
    output logic             valid,
    input  logic             ready,
    output logic [WIDTH-1:0] data
);
    always_ff @(posedge clk) begin
        if (rst) begin
            valid <= 1'b0;
            data  <= '0;
        end else if (!valid || ready) begin       // 手里空着，或者手里的正好被收走
            valid <= want && ready;               // 先等对方给 ready，自己再举 valid
            if (want && ready) data <= data + 1'b1;
        end                                       // 否则原样举着：不撤，不改
    end
endmodule

// 下游：收下一个数之后要忙 2 个周期，这期间不收新的
module receiver #(
    parameter int WIDTH = 8,
    parameter bit SHY   = 1'b0                    // 1：看见 valid 才给 ready
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             valid,
    output logic             ready,
    input  logic [WIDTH-1:0] data,
    output logic             got,                 // 为 1 的周期：又记下了一个数
    output logic [WIDTH-1:0] item
);
    logic [1:0] busy;                             // 还要忙几个周期

    assign ready = (busy == 2'd0) && (!SHY || valid);

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 2'd0;
            got  <= 1'b0;
        end else begin
            got <= valid && ready;                // 两根线都是 1，才算传成
            if (valid && ready)    busy <= 2'd2;
            else if (busy != 2'd0) busy <= busy - 1'b1;
        end
    end

    always_ff @(posedge clk) begin
        if (valid && ready) item <= data;
    end
endmodule
