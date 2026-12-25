// 同一串 16 位，两种看法：按字段看，或者按字节看。union 里的成员共用同一批位，不多花一根线
module two_views (
    input  logic [15:0] raw,
    output logic [3:0]  lamp,
    output logic [7:0]  first,
    output logic [7:0]  second
);
    typedef union packed {
        panel_pkg::cmd_t cmd;
        logic [1:0][7:0] bytes;
    } view_t;

    view_t v;

    assign v      = raw;
    assign lamp   = v.cmd.lamp;
    assign first  = v.bytes[1];             // 高的一半
    assign second = v.bytes[0];
endmodule
