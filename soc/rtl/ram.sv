// RAM：两个读口（取指、访存），一个按字节写的写口。
//   SYNC = 0   异步读：给出地址，数据马上出来。仿真里最省事，但 FPGA 的块 RAM 做不到。
//   SYNC = 1   在时钟的下降沿读、写：块 RAM 就是这样工作的（第 16 章）。
//              处理器在上升沿给出地址，半个周期后存储器动作，再过半个周期处理器在下一个上升沿用到数据，
//              所以从处理器看过去，它和异步读没有区别。
module ram #(
    parameter int WORDS = 16384,               // 大小，以 32 位的字计
    parameter     INIT  = "",                  // 上电时的内容（$readmemh 格式）；仿真时也可以用 +hex=文件
    parameter bit SYNC  = 1'b0
) (
    input  logic                     clk,
    input  logic [$clog2(WORDS)-1:0] iaddr,    // 取指口
    output logic [31:0]              irdata,
    input  logic [$clog2(WORDS)-1:0] daddr,    // 访存口
    output logic [31:0]              drdata,
    input  logic [3:0]               wstrb,    // 哪几个字节要写
    input  logic [31:0]              wdata
);
    logic [31:0] mem [WORDS];

    if (SYNC) begin : g_sync
        always_ff @(negedge clk) begin
            for (int i = 0; i < 4; i++)
                if (wstrb[i]) mem[daddr][8*i +: 8] <= wdata[8*i +: 8];
            irdata <= mem[iaddr];
            drdata <= mem[daddr];
        end
    end else begin : g_async
        always_ff @(posedge clk) begin
            for (int i = 0; i < 4; i++)
                if (wstrb[i]) mem[daddr][8*i +: 8] <= wdata[8*i +: 8];
        end
        assign irdata = mem[iaddr];
        assign drdata = mem[daddr];
    end

`ifdef SYNTHESIS
    initial if (INIT != "") $readmemh(INIT, mem);
`else
    // 仿真：+hex=文件 给出要运行的程序，每行一个 32 位的字，从地址 0 往上放
    string       hex_file;
    int          fd, nwords;
    logic [31:0] word;
    initial begin
        for (int i = 0; i < WORDS; i++) mem[i] = 32'd0;
        if ($value$plusargs("hex=%s", hex_file)) begin
            fd = $fopen(hex_file, "r");
            if (fd == 0) $fatal(1, "打不开 %s", hex_file);
            nwords = 0;
            while ($fscanf(fd, "%h", word) == 1) begin
                mem[nwords] = word;
                nwords++;
            end
            $fclose(fd);
        end else if (INIT != "") begin
            $readmemh(INIT, mem);
        end
    end
`endif
endmodule
