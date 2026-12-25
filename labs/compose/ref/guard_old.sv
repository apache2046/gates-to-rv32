// 四路超限报警器的老版本。练习 refactor 的测试台拿它当标准，不要改
module guard_old (
    input  logic       clk,
    input  logic       rst,
    input  logic       wr,
    input  logic [3:0] addr,
    input  logic [7:0] wdata,
    input  logic       smp_valid,
    input  logic [1:0] smp_ch,
    input  logic [7:0] smp_data,
    input  logic [1:0] rd_ch,
    output logic [7:0] peak,
    output logic [3:0] alarm,
    output logic       buzz
);
    logic [7:0] h0, h1, h2, h3;
    logic [7:0] l0, l1, l2, l3;
    logic [3:0] n0, n1, n2, n3;
    logic [3:0] c0, c1, c2, c3;
    logic [1:0] s0, s1, s2, s3;
    logic [7:0] p0, p1, p2, p3;
    logic [7:0] tmp;

    always_ff @(posedge clk) begin
        if (rst) begin
            h0 <= 255; h1 <= 255; h2 <= 255; h3 <= 255;
            l0 <= 0;   l1 <= 0;   l2 <= 0;   l3 <= 0;
            n0 <= 1;   n1 <= 1;   n2 <= 1;   n3 <= 1;
        end else if (wr) begin
            if (addr == 0)  h0 <= wdata;
            if (addr == 1)  h1 <= wdata;
            if (addr == 2)  h2 <= wdata;
            if (addr == 3)  h3 <= wdata;
            if (addr == 4)  l0 <= wdata;
            if (addr == 5)  l1 <= wdata;
            if (addr == 6)  l2 <= wdata;
            if (addr == 7)  l3 <= wdata;
            if (addr == 8)  n0 <= wdata;
            if (addr == 9)  n1 <= wdata;
            if (addr == 10) n2 <= wdata;
            if (addr == 11) n3 <= wdata;
        end
    end

    // 0
    always_ff @(posedge clk) begin
        if (rst) begin
            s0 <= 0;
            c0 <= 0;
            p0 <= 0;
        end else begin
            if (smp_valid && smp_ch == 0) begin
                case (s0)
                    0, 1: begin
                        if (smp_data > h0) begin
                            if (c0 + 1 >= n0) begin
                                s0 <= 2;
                                c0 <= 0;
                                p0 <= smp_data;
                            end else begin
                                s0 <= 1;
                                c0 <= c0 + 1;
                            end
                        end else begin
                            s0 <= 0;
                            c0 <= 0;
                        end
                    end
                    2, 3: begin
                        if (smp_data > p0) p0 <= smp_data;
                        if (smp_data < l0) s0 <= 0;
                    end
                endcase
            end
            if (wr && addr == 12 && s0 == 2) s0 <= 3;
        end
    end

    // 1
    always_ff @(posedge clk) begin
        if (rst) begin
            s1 <= 0;
            c1 <= 0;
            p1 <= 0;
        end else begin
            if (smp_valid && smp_ch == 1) begin
                case (s1)
                    0, 1: begin
                        if (smp_data > h1) begin
                            if (c1 + 1 >= n1) begin
                                s1 <= 2;
                                c1 <= 0;
                                p1 <= smp_data;
                            end else begin
                                s1 <= 1;
                                c1 <= c1 + 1;
                            end
                        end else begin
                            s1 <= 0;
                            c1 <= 0;
                        end
                    end
                    2, 3: begin
                        if (smp_data > p1) p1 <= smp_data;
                        if (smp_data < l1) s1 <= 0;
                    end
                endcase
            end
            if (wr && addr == 13 && s1 == 2) s1 <= 3;
        end
    end

    // 2
    always_ff @(posedge clk) begin
        if (rst) begin
            s2 <= 0;
            c2 <= 0;
            p2 <= 0;
        end else begin
            if (smp_valid && smp_ch == 2) begin
                case (s2)
                    0, 1: begin
                        if (smp_data > h2) begin
                            if (c2 + 1 >= n2) begin
                                s2 <= 2;
                                c2 <= 0;
                                p2 <= smp_data;
                            end else begin
                                s2 <= 1;
                                c2 <= c2 + 1;
                            end
                        end else begin
                            s2 <= 0;
                            c2 <= 0;
                        end
                    end
                    2, 3: begin
                        if (smp_data > p2) p2 <= smp_data;
                        if (smp_data < l2) s2 <= 0;
                    end
                endcase
            end
            if (wr && addr == 14 && s2 == 2) s2 <= 3;
        end
    end

    // 3
    always_ff @(posedge clk) begin
        if (rst) begin
            s3 <= 0;
            c3 <= 0;
            p3 <= 0;
        end else begin
            if (smp_valid && smp_ch == 3) begin
                case (s3)
                    0, 1: begin
                        if (smp_data > h3) begin
                            if (c3 + 1 >= n3) begin
                                s3 <= 2;
                                c3 <= 0;
                                p3 <= smp_data;
                            end else begin
                                s3 <= 1;
                                c3 <= c3 + 1;
                            end
                        end else begin
                            s3 <= 0;
                            c3 <= 0;
                        end
                    end
                    2, 3: begin
                        if (smp_data > p3) p3 <= smp_data;
                        if (smp_data < l3) s3 <= 0;
                    end
                endcase
            end
            if (wr && addr == 15 && s3 == 2) s3 <= 3;
        end
    end

    always_comb begin
        case (rd_ch)
            0: peak = p0;
            1: peak = p1;
            2: peak = p2;
            3: peak = p3;
        endcase
    end

    assign tmp = {4'd0, alarm};
    assign alarm[0] = s0 >= 2;
    assign alarm[1] = s1 >= 2;
    assign alarm[2] = s2 >= 2;
    assign alarm[3] = s3 >= 2;
    assign buzz = s0 == 2 || s1 == 2 || s2 == 2 || s3 == 2;
endmodule
