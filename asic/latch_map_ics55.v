// 把 Yosys 的通用锁存器换成 ICsprout55 库里的锁存器单元（dfflibmap 只认触发器）
module \$_DLATCH_P_ (input E, input D, output Q);
    LATQX1_9TSVT _TECHMAP_REPLACE_ (.D (D), .CK (E), .Q (Q));
endmodule

module \$_DLATCH_N_ (input E, input D, output Q);
    LATNQX1_9TSVT _TECHMAP_REPLACE_ (.D (D), .CKN (E), .Q (Q));
endmodule
