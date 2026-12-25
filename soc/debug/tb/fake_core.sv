// 测试台用：一颗假的处理器，只有调试口这一面是真的。时序照 cpu/sys/rtl/debug.sv 的约定，每件事花多久是随机的。
//   haltreq 是电平：举着它，过几个周期就停；停着的时候给一个周期的 resumereq，过几个周期放开（真的处理器要先清 cache）
//   停着、手上又没有事，cmd_ready 才是 1；收下一条命令，过几个周期 rsp_valid 高一个周期
//   step = 1 时，放开以后走一条指令就又停下
module fake_core #(
    parameter int SEED = 5
) (
    input  logic              clk,
    input  logic              rst,
    input  logic              haltreq,
    input  logic              resumereq,
    output logic              halted,
    input  logic              cmd_valid,
    output logic              cmd_ready,
    input  sys_pkg::dbg_cmd_t cmd,
    output logic              rsp_valid,
    output logic [31:0]       rsp_data,
    output logic              rsp_err
);
    logic [31:0] gpr [0:31], csr [0:3], mem [0:255];         // CSR 只有四个：7b0 – 7b3；存储器 1 KiB，从 8000_0000 起
    logic        step = 1'b0;
    int          seed = SEED, wait_ = 0, resumed = 0, commands = 0;
    logic        busy = 1'b0, leaving = 1'b0;
    sys_pkg::dbg_cmd_t now;

    function automatic int few();
        few = int'($unsigned($random(seed)) % 6);
    endfunction

    assign cmd_ready = halted && !busy && !resumereq && !leaving && wait_ == 0;

    always_ff @(posedge clk) begin
        rsp_valid <= 1'b0;
        rsp_err   <= 1'b0;
        rsp_data  <= 32'hxxxx_xxxx;                          // 不在应答的那个周期去看它，就会看到 x
        if (rst) begin
            halted  <= 1'b0;
            busy    <= 1'b0;
            leaving <= 1'b0;
            wait_   <= few();
        end else if (resumereq && halted) begin
            leaving <= 1'b1;
            wait_   <= 3 + few();
        end else if (wait_ != 0) begin
            wait_ <= wait_ - 1;
        end else if (!halted) begin
            if (haltreq || step) halted <= 1'b1;
        end else if (leaving) begin
            halted  <= 1'b0;
            leaving <= 1'b0;
            resumed <= resumed + 1;
            wait_   <= few();
        end else if (cmd_valid && cmd_ready) begin
            now   <= cmd;
            busy  <= 1'b1;
            wait_ <= few();
        end else if (busy) begin
            busy      <= 1'b0;
            commands  <= commands + 1;
            rsp_valid <= 1'b1;
            case (now.kind)
                sys_pkg::DBG_GPR: begin
                    rsp_data <= gpr[now.addr[4:0]];
                    if (now.write && now.addr[4:0] != 5'd0) gpr[now.addr[4:0]] <= now.wdata;
                end
                sys_pkg::DBG_CSR: begin
                    rsp_err  <= now.addr[11:2] != 10'h1ec;
                    rsp_data <= csr[now.addr[1:0]];
                    if (now.write && now.addr[11:2] == 10'h1ec) csr[now.addr[1:0]] <= now.wdata;
                end
                default: begin                               // 存储器：窄的读，数据在低位，高位补 0
                    rsp_err <= now.addr[31:10] != 22'h20_0000 || (now.size == 2'd1 && now.addr[0]) || (now.size == 2'd2 && now.addr[1:0] != 2'd0);
                    case (now.size)
                        2'd0:    rsp_data <= {24'd0, mem[now.addr[9:2]][8 * now.addr[1:0] +: 8]};
                        2'd1:    rsp_data <= {16'd0, mem[now.addr[9:2]][16 * now.addr[1] +: 16]};
                        default: rsp_data <= mem[now.addr[9:2]];
                    endcase
                    if (now.write && now.addr[31:10] == 22'h20_0000)
                        case (now.size)
                            2'd0:    mem[now.addr[9:2]][8 * now.addr[1:0] +: 8]  <= now.wdata[7:0];
                            2'd1:    if (!now.addr[0]) mem[now.addr[9:2]][16 * now.addr[1] +: 16] <= now.wdata[15:0];
                            default: if (now.addr[1:0] == 2'd0) mem[now.addr[9:2]] <= now.wdata;
                        endcase
                end
            endcase
        end
    end
endmodule
