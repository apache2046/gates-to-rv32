// 练习 arb_chk 用的仲裁器。V = 0 是正确的；V = 1 – 5 各藏了一个错。
// 先做练习，再往下看。
module arb_dut #(
    parameter int V = 0
) (
    input  logic       clk,
    input  logic       rst,
    input  logic [3:0] req,
    output logic [3:0] gnt
);
    logic [1:0] last;                        // 上一次中选的是谁
    logic [3:0] rr;
    logic [3:0] req_q;                       // 上个周期的请求
    logic       fresh;                       // 上个周期是歇过之后的头一个周期，而且四个一起来

    // round-robin：从 last 的下一个开始找
    always_comb begin
        rr = 4'd0;
        for (int k = 4; k >= 1; k--)
            if (req[2'(last + k)]) rr = 4'd1 << 2'(last + k);
    end

    always_comb begin
        gnt = rr;
        case (V)
            1: gnt = req & (~req + 4'd1);                                         // 固定优先级
            2: if (last == 2'd2 && req == 4'b1011) gnt = rr | 4'b0001;            // 某个角落里多给一个
            3: if (last == 2'd1 && !req[2] && req[3]) gnt = 4'b0100;              // 指针指着谁就给谁
            4: if (req_q == 4'd0 && req == 4'd1 << 2'(last + 2'd1)) gnt = 4'd0;   // 从没人要到有人要，愣了一个周期
            5: if (fresh && req == 4'b1111) gnt = 4'd1 << last;                   // 歇过之后四个一起来，头一个连着走两次
            default: ;
        endcase
    end

    always_ff @(posedge clk) begin
        req_q <= rst ? 4'd0 : req;
        fresh <= !rst && req_q == 4'd0 && req == 4'b1111;
        if (rst) last <= 2'd3;
        else
            for (int i = 0; i < 4; i++)
                if (gnt[i]) last <= 2'(i);
    end
endmodule
