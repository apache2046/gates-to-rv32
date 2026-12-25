// 改写之后的 ALU：三个移位器合成一个（左移 = 把位的次序倒过来，右移，再倒回来），比较改用两个数直接比。
// 行为应当和 alu.sv 一模一样，这正是要请工具证明的事
module alu (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [3:0]  op,
    output logic [31:0] y
);
    localparam logic [3:0] SUB = 4'b1000, SLL = 4'b0001, SLT = 4'b0010, SLTU = 4'b0011,
                           XOR = 4'b0100, SRL = 4'b0101, SRA = 4'b1101, OR = 4'b0110, AND = 4'b0111;

    function automatic logic [31:0] flip(input logic [31:0] x);
        for (int i = 0; i < 32; i++) flip[i] = x[31 - i];
    endfunction

    logic [31:0] add_y, sh_in, sh_out;
    logic        fill, lt;

    assign add_y  = (op == SUB) ? a - b : a + b;
    assign sh_in  = (op == SLL) ? flip(a) : a;
    assign fill   = (op == SRA) && a[31];
    assign sh_out = 32'({{32{fill}}, sh_in} >> b[4:0]);

    // 有符号比较：两个数的符号位都翻一下，就变成了无符号比较
    assign lt = {a[31] ^ (op == SLT), a[30:0]} < {b[31] ^ (op == SLT), b[30:0]};

    always_comb begin
        case (op)
            SLL:       y = flip(sh_out);
            SRL, SRA:  y = sh_out;
            SLT, SLTU: y = {31'b0, lt};
            XOR:       y = a ^ b;
            OR:        y = a | b;
            AND:       y = a & b;
            default:   y = add_y;
        endcase
    end
endmodule
