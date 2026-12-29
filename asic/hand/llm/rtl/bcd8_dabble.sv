// 加三移位：每次左移一位，移位以前，凡是大于等于 5 的数码先加 3。
module bcd8 (
    input  logic [7:0] x,
    output logic [1:0] h,
    output logic [3:0] t,
    output logic [3:0] o
);
    always_comb begin
        {h, t, o} = '0;
        for (int i = 7; i >= 0; i--) begin
            if (o >= 5) o = o + 4'd3;
            if (t >= 5) t = t + 4'd3;
            {h, t, o} = {h[0], t, o, x[i]};
        end
    end
endmodule
