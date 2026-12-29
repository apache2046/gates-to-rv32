// 分成高低两组，每组四个。先看起点那一组里起点以上的，再看另一组，最后看起点那一组剩下的。
module rr8 (
    input  logic [7:0] req,
    input  logic [2:0] ptr,
    output logic [7:0] gnt
);
    logic [3:0] s, z, u, gs, gz;
    assign {z, s} = ptr[2] ? {req[3:0], req[7:4]} : req;
    assign u   = s & (4'hf << ptr[1:0]);
    assign gs  = |u ? u & (~u + 4'd1) : |z ? 4'd0 : s & (~s + 4'd1);
    assign gz  = |u ? 4'd0 : z & (~z + 4'd1);
    assign gnt = ptr[2] ? {gs, gz} : {gz, gs};
endmodule
