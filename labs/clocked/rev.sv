// “从波形反推代码”用的九小段电路：每题三种写法 a、b、c，端口一样，只有中间那几行不同

// ── 第一题：d 进，y 出 ──
module rev1a (input logic clk, input logic d, output logic y);
    logic d_q;
    always_ff @(posedge clk) d_q <= d;
    assign y = d && !d_q;
endmodule

module rev1b (input logic clk, input logic d, output logic y);
    logic d_q;
    always_ff @(posedge clk) begin
        d_q <= d;
        y   <= d && !d_q;
    end
endmodule

module rev1c (input logic clk, input logic d, output logic y);
    always_ff @(posedge clk) y <= d;
endmodule

// ── 第二题：带 rst 和 en 的计数器 ──
module rev2a (input logic clk, input logic rst, input logic en, output logic [3:0] q);
    always_ff @(posedge clk) begin
        if (rst)     q <= 4'd0;
        else if (en) q <= q + 4'd1;
    end
endmodule

module rev2b (input logic clk, input logic rst, input logic en, output logic [3:0] q);
    always_ff @(posedge clk) begin
        if (en) begin
            if (rst) q <= 4'd0;
            else     q <= q + 4'd1;
        end
    end
endmodule

module rev2c (input logic clk, input logic rst, input logic en, output logic [3:0] q);
    always_ff @(posedge clk or posedge rst) begin
        if (rst)     q <= 4'd0;
        else if (en) q <= q + 4'd1;
    end
endmodule

// ── 第三题：两个互相喂的寄存器，复位成 x = 0、y = 1 ──
module rev3a (input logic clk, input logic rst, output logic [7:0] x, output logic [7:0] y);
    always_ff @(posedge clk) begin
        if (rst) begin
            x <= 8'd0;
            y <= 8'd1;
        end else begin
            x <= y;
            y <= x + y;
        end
    end
endmodule

module rev3b (input logic clk, input logic rst, output logic [7:0] x, output logic [7:0] y);
    always_ff @(posedge clk) begin
        if (rst) begin
            x = 8'd0;
            y = 8'd1;
        end else begin
            x = y;
            y = x + y;
        end
    end
endmodule

module rev3c (input logic clk, input logic rst, output logic [7:0] x, output logic [7:0] y);
    always_ff @(posedge clk) begin
        if (rst) begin
            x <= 8'd0;
            y <= 8'd1;
        end else begin
            y <= x + y;
            x <= y;
        end
    end
endmodule
