// 互连（crossbar）：NM 个主设备，NS 个从设备。去不同从设备的访问可以同时进行，撞在同一个从设备上的排队。
//
//   第 s 个从设备认领满足 (地址 & MASK[s]) == BASE[s] 的地址；谁都不认领的，交给里面自带的默认从设备（回答出错）。
//   空着的一项写 BASE = 1、MASK = 0：谁也不会落进来。BASE、MASK 每项 32 位，第 0 个从设备在最低 32 位；端口上的数组同样第 0 个在最低位。
module mbus_xbar #(
    parameter int               NM     = 2,
    parameter int               NS     = 2,
    parameter logic [NS*32-1:0] BASE   = {32'h1000_0000, 32'h0000_0000},
    parameter logic [NS*32-1:0] MASK   = {32'hf000_0000, 32'hf000_0000},
    parameter logic [NM-1:0]    URGENT = '0              // 为 1 的主设备优先，见 arb_rr.sv
) (
    input  logic                               clk,
    input  logic                               rst,
    input  logic [NM-1:0][mbus_pkg::REQ_W-1:0] m_req,
    output logic [NM-1:0][mbus_pkg::RSP_W-1:0] m_rsp,
    output logic [NS-1:0][mbus_pkg::REQ_W-1:0] s_req,
    input  logic [NS-1:0][mbus_pkg::RSP_W-1:0] s_rsp
);
    localparam int NP = NS + 1;                          // 多出来的一个口接默认从设备
    localparam int RW = mbus_pkg::RSP_W;

    logic [NP-1:0][NM-1:0] want, owner, held;            // [从口][主设备]，含义见 mbus_port.sv
    logic [NP-1:0][RW-1:0] back;                         // 每个从口给它的 owner 的响应

    for (genvar m = 0; m < NM; m++) begin : g_master
        // ── 译码：这个主设备的请求归哪个从口 ──
        mbus_pkg::req_t q;
        logic [NS-1:0]  hit;
        logic [NP-1:0]  mine;                            // 哪个从口上正进行着它的访问
        assign q = m_req[m];
        for (genvar s = 0; s < NS; s++) begin : g_hit
            assign hit[s] = (q.a_addr & MASK[32*s +: 32]) == BASE[32*s +: 32];
        end
        for (genvar s = 0; s < NP; s++) begin : g_want
            assign mine[s]    = held[s][m];
            assign want[s][m] = q.a_valid && (mine == '0) && (s < NS ? hit[s % NS] : hit == '0);
        end

        // ── 响应送回：接通了哪个从口，就看哪个 ──
        logic [NP*RW-1:0] part;
        logic [RW-1:0]    sum;
        for (genvar s = 0; s < NP; s++) begin : g_part
            assign part[RW*s +: RW] = owner[s][m] ? back[s] : '0;
        end
        always_comb begin
            sum = '0;
            for (int s = 0; s < NP; s++) sum = sum | part[RW*s +: RW];
        end
        assign m_rsp[m] = sum;

        logic unused;                                    // 译码只看请求和地址，其余的线在 mbus_port 里用
        assign unused = &{1'b0, q};
    end

    for (genvar s = 0; s < NP; s++) begin : g_slave
        mbus_pkg::req_t to_slave;
        mbus_pkg::rsp_t from_slave, to_owner;
        mbus_port #(.NM(NM), .URGENT(URGENT)) u_port (
            .clk, .rst, .want(want[s]), .m_req, .owner(owner[s]), .held(held[s]), .m_rsp(to_owner), .s_req(to_slave), .s_rsp(from_slave)
        );
        assign back[s] = to_owner;
        if (s < NS) begin : g_real
            assign s_req[s]   = to_slave;
            assign from_slave = s_rsp[s];
        end else begin : g_default
            mbus_err u_err (.clk, .rst, .req(to_slave), .rsp(from_slave));
        end
        if ($bits(to_slave) != mbus_pkg::REQ_W || $bits(from_slave) != RW) begin : g_width
            $error("mbus_pkg 里的 REQ_W、RSP_W 和结构体的宽度不一致");
        end
    end

    // 地址表写错是最难查的一类错误：两项重叠时，一次访问会同时送到两个从设备。编译时就查出来
    for (genvar i = 0; i < NS; i++) begin : g_check
        for (genvar j = i + 1; j < NS; j++) begin : g_pair
            if (MASK[32*i +: 32] != 32'd0 && MASK[32*j +: 32] != 32'd0
                && ((BASE[32*i +: 32] ^ BASE[32*j +: 32]) & MASK[32*i +: 32] & MASK[32*j +: 32]) == 32'd0) begin : g_overlap
                $error("mbus_xbar：第 %0d 项和第 %0d 项的地址范围重叠", i, j);
            end
        end
    end
endmodule
