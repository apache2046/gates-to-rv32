# 网络的权重和 100 张测试图，由 accel/quantize.py 生成。.incbin 把文件的内容原样放进来，路径从 soc/ 算起
        .section .rodata
        .globl  w1, w2, images, labels
        .balign 32
w1:     .incbin "accel/data/w1.bin"             # 32 行，每行 int32 的偏置 + 64 个 int8
        .balign 32
w2:     .incbin "accel/data/w2.bin"             # 10 行，每行 int32 的偏置 + 32 个 int8
        .balign 32
images: .incbin "accel/data/images.bin"         # 100 张，每张 64 个像素，0 – 16
labels: .incbin "accel/data/labels.bin"         # 100 个答案
