# if (a > b) m = a; else m = b;
        li    a0, -3           # a
        li    a1, 8            # b
        ble   a0, a1, else     # 条件反过来写：a > b 不成立，就跳到 else
        mv    a2, a0           # m = a
        j     end              # 这一支做完了，跳过另一支
else:   mv    a2, a1           # m = b
end:    ebreak
