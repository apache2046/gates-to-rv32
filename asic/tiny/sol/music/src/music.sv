// 放《小星星》的前十四个音。时钟 100 kHz；曲子是一张小表，每个音只记“半个周期有几个时钟”。
module music (
    input  logic clk,
    input  logic rst,
    input  logic play,                      // 0：安静，而且回到第一个音
    output logic audio
);
    localparam int BEAT = 25000;            // 一拍 0.25 s
    localparam int GAP  = 3000;             // 每个音最后 30 ms 不出声，同一个音连着来才听得出是两下

    logic [3:0]  n;                         // 第几个音
    logic [14:0] t;                         // 这一拍过了几个时钟
    logic        second;                    // 长音的第二拍
    logic [7:0]  half, h;                   // 半个周期的长度；已经数了多少

    always_comb
        case (n)
            4'd2, 4'd3, 4'd6:  half = 8'd128;      // G4  392.0 Hz
            4'd4, 4'd5:        half = 8'd114;      // A4  440.0
            4'd7, 4'd8:        half = 8'd143;      // F4  349.2
            4'd9, 4'd10:       half = 8'd152;      // E4  329.6
            4'd11, 4'd12:      half = 8'd170;      // D4  293.7
            default:           half = 8'd191;      // C4  261.6
        endcase

    wire is_long = n == 4'd6 || n == 4'd13;
    wire ending  = !is_long || second;             // 这个音的最后一拍
    wire quiet   = ending && t >= 15'(BEAT - GAP);

    always_ff @(posedge clk) begin
        if (rst || !play) begin
            n <= 4'd0;
            t <= 15'd0;
            second <= 1'b0;
            h <= 8'd0;
            audio <= 1'b0;
        end else begin
            // 拍子
            if (t == 15'(BEAT - 1)) begin
                t <= 15'd0;
                second <= !ending;
                if (ending) n <= n == 4'd13 ? 4'd0 : n + 4'd1;
            end else begin
                t <= t + 15'd1;
            end
            // 方波：每数满半个周期翻一次
            if (quiet) begin
                h <= 8'd0;
                audio <= 1'b0;
            end else if (h == half - 8'd1) begin
                h <= 8'd0;
                audio <= !audio;
            end else begin
                h <= h + 8'd1;
            end
        end
    end
endmodule
