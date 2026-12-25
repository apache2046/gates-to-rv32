// 同一个需求的三种做法：d 从 0 变成 1 时，报一声（高一个周期）。放在一个模块里，方便对比波形。
module rise3 (
    input  logic clk,
    input  logic rst,
    input  logic d,
    output logic p_moore,       // Moore：输出只看状态
    output logic p_mealy,       // Mealy：输出还看当前的 d
    output logic p_reg          // Mealy 的输出再过一只触发器
);
    // ── Moore：“刚刚升上来”自己是一个状态 ──
    typedef enum logic [1:0] {
        LOW, ROSE, HIGH
    } moore_t;
    moore_t mo;

    always_ff @(posedge clk) begin
        if (rst)            mo <= LOW;
        else if (!d)        mo <= LOW;
        else if (mo == LOW) mo <= ROSE;
        else                mo <= HIGH;
    end
    assign p_moore = (mo == ROSE);

    // ── Mealy：只记“上一个周期是高是低”，两个状态就够 ──
    typedef enum logic {WAS0, WAS1} mealy_t;
    mealy_t me;

    always_ff @(posedge clk) begin
        if (rst)    me <= WAS0;
        else if (d) me <= WAS1;
        else        me <= WAS0;
    end
    assign p_mealy = (me == WAS0) && d;

    // ── 登记输出：把 p_mealy 存进触发器再送出去 ──
    always_ff @(posedge clk) begin
        if (rst) p_reg <= 1'b0;
        else     p_reg <= p_mealy;
    end
endmodule
