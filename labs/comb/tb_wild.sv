// casez 和 casex 差在哪：同一张 4 位的优先编码表，两种写法各来一份，喂进去的输入里带着 x
`timescale 1ns/1ps
module tb_wild;
    logic [3:0] req;
    logic [1:0] iz, ix;
    logic       vz, vx;

    always_comb begin
        vz = 1'b1;
        casez (req)
            4'b1???: iz = 2'd3;
            4'b01??: iz = 2'd2;
            4'b001?: iz = 2'd1;
            4'b0001: iz = 2'd0;
            default: begin iz = 2'd0; vz = 1'b0; end
        endcase
    end

    always_comb begin
        vx = 1'b1;
        casex (req)
            4'b1???: ix = 2'd3;
            4'b01??: ix = 2'd2;
            4'b001?: ix = 2'd1;
            4'b0001: ix = 2'd0;
            default: begin ix = 2'd0; vx = 1'b0; end
        endcase
    end

    initial begin
        $display("  req     casez             casex");
        req = 4'b0110; #1 $display("  %b    valid=%b idx=%0d     valid=%b idx=%0d", req, vz, iz, vx, ix);
        req = 4'b0000; #1 $display("  %b    valid=%b idx=%0d     valid=%b idx=%0d", req, vz, iz, vx, ix);
        req = 4'bxxxx; #1 $display("  %b    valid=%b idx=%0d     valid=%b idx=%0d", req, vz, iz, vx, ix);
        $finish;
    end
endmodule
