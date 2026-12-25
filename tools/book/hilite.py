"""Small regex highlighters for the languages that appear in the book.

`highlight(src, lang)` returns HTML with <span class="tk-x"> tokens:
k keyword · t type · n number · s string · c comment · f function / system task · p preprocessor, directive, label
"""
from __future__ import annotations

import re
from html import escape

SV_KEYWORDS = """
module endmodule input output inout assign always always_ff always_comb always_latch initial final begin end if else
case casez casex endcase default unique unique0 priority for foreach while do repeat forever break continue return
function endfunction task endtask automatic static generate endgenerate genvar parameter localparam typedef enum struct
union packed package endpackage import export interface endinterface modport posedge negedge or and not xor nand nor xnor buf
assert assume cover property endproperty sequence endsequence disable iff inside wait fork join join_any join_none
class endclass new extends virtual rand randc constraint covergroup endgroup coverpoint bins program endprogram
defparam specify endspecify primitive endprimitive table endtable timeunit timeprecision this super null
""".split()
SV_TYPES = "logic wire reg bit byte shortint int longint integer real realtime time string void signed unsigned tri supply0 supply1 event var const ref".split()
C_KEYWORDS = "if else for while do switch case default break continue return sizeof typedef struct union enum static const volatile extern inline goto asm __asm__ __attribute__".split()
C_TYPES = "void char short int long unsigned signed float double uint8_t uint16_t uint32_t uint64_t int8_t int16_t int32_t int64_t size_t bool".split()
PY_KEYWORDS = "def class return if elif else for while in not and or is import from as with try except finally raise pass break continue lambda yield assert async await global nonlocal None True False".split()
SH_COMMANDS = """make gmake iverilog vvp verilator yosys netlistsvg sby gtkwave surfer nextpnr-ice40 nextpnr-ecp5 icepack icetime iceprog ecppack python3 python
git cd ls cat mkdir cp mv rm echo export source eval brew apt sudo tar curl wget which open code diff grep head tail riscv64-elf-gcc riscv64-elf-objdump
riscv64-elf-objcopy riscv64-unknown-elf-gcc riscv64-elf-as riscv64-elf-ld xdg-open""".split()
RV_REGS = ["zero", "ra", "sp", "gp", "tp", "fp"] + [f"x{i}" for i in range(32)] + [f"t{i}" for i in range(7)] + \
          [f"s{i}" for i in range(12)] + [f"a{i}" for i in range(8)]


def _words(words: list[str]) -> str:
    return r"\b(?:" + "|".join(sorted(map(re.escape, words), key=len, reverse=True)) + r")\b"


def _rules(*pairs: tuple[str, str]) -> re.Pattern:
    return re.compile("|".join(f"(?P<g{i}_{cls}>{rx})" for i, (cls, rx) in enumerate(pairs)), re.M | re.S)


LEXERS: dict[str, re.Pattern] = {
    "sv": _rules(
        ("c", r"//[^\n]*|/\*.*?\*/"), ("s", r'"(?:\\.|[^"\\\n])*"'),
        ("p", r"`[A-Za-z_]\w*"), ("f", r"\$[A-Za-z_]\w*"),
        ("n", r"\b\d*'[sS]?[bBoOdDhH][0-9a-fA-F_xXzZ?]+|'[01xXzZ]\b|\b\d[\d_]*(?:\.\d+)?(?:ns|ps|us|ms|fs|s)?\b"),
        ("k", _words(SV_KEYWORDS)), ("t", _words(SV_TYPES)),
    ),
    "asm": _rules(
        ("c", r"#[^\n]*|//[^\n]*"), ("s", r'"(?:\\.|[^"\\\n])*"'),
        ("p", r"^[ \t]*[A-Za-z_.$][\w.$]*:|^[ \t]*\d+:|(?<![\w.])\.[A-Za-z_]\w*|%\w+"),
        ("t", _words(RV_REGS)),
        ("n", r"(?<![\w.])-?(?:0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)\b"),
        ("k", r"(?:(?<=\n)|(?<=:)|^)[ \t]*[a-z][a-z0-9.]*\b"),
    ),
    "c": _rules(
        ("c", r"//[^\n]*|/\*.*?\*/"), ("s", r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])+\''),
        ("p", r"^[ \t]*#[ \t]*\w+"), ("n", r"\b(?:0[xX][0-9a-fA-F]+[uUlL]*|\d+(?:\.\d+)?[uUlLfF]*)\b"),
        ("k", _words(C_KEYWORDS)), ("t", _words(C_TYPES)), ("f", r"\b[A-Za-z_]\w*(?=\()"),
    ),
    "py": _rules(
        ("c", r"#[^\n]*"), ("s", r'"""(?:.|\n)*?"""|\'\'\'(?:.|\n)*?\'\'\'|[frbFRB]{0,2}"(?:\\.|[^"\\\n])*"|[frbFRB]{0,2}\'(?:\\.|[^\'\\\n])*\''),
        ("n", r"\b(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*(?:\.\d+)?)\b"),
        ("k", _words(PY_KEYWORDS)), ("p", r"^[ \t]*@\w+"), ("f", r"\b[A-Za-z_]\w*(?=\()"),
    ),
    "sh": _rules(
        ("c", r"(?:^|(?<=\s))#[^\n]*"), ("s", r'"(?:\\.|[^"\\])*"|\'[^\']*\''),
        ("p", r"\$\{?\w+\}?|\$\([^)]*\)"), ("k", r"(?:^|(?<=\n)|(?<=&& )|(?<=\| ))[ \t]*" + _words(SH_COMMANDS).replace(r"\b(?:", r"(?:", 1)),
        ("t", r"(?<=\s)--?[A-Za-z][\w-]*"),
    ),
    "make": _rules(
        ("c", r"#[^\n]*"), ("p", r"^[A-Za-z_.%/$(){}-][\w.%/$(){} -]*:(?!=)"), ("f", r"\$[({][^)}]*[)}]|\$[@<^*?]"),
        ("k", r"^(?:include|ifeq|ifneq|ifdef|ifndef|else|endif|export|define|endef|\.PHONY)\b"),
        ("t", r"^[A-Za-z_]\w*(?=\s*[:+?]?=)"),
    ),
    "ys": _rules(
        ("c", r"#[^\n]*"), ("s", r'"[^"\n]*"'), ("p", r"^\[[^\]\n]+\]"),
        ("k", r"(?:^|(?<=\n)|(?<=; ))[ \t]*[a-z_][a-z0-9_]*\b"), ("t", r"(?<=\s)--?[A-Za-z][\w-]*"),
        ("n", r"\b\d+\b"),
    ),
    "json": _rules(("s", r'"(?:\\.|[^"\\\n])*"(?=\s*:)'), ("f", r'"(?:\\.|[^"\\\n])*"'), ("n", r"-?\b\d+(?:\.\d+)?\b"), ("k", r"\b(?:true|false|null)\b")),
}
ALIASES = {"systemverilog": "sv", "verilog": "sv", "v": "sv", "s": "asm", "python": "py", "bash": "sh", "shell": "sh",
           "makefile": "make", "yosys": "ys", "sby": "ys", "cpp": "c", "h": "c", "ld": "c", "tcl": "ys", "pcf": "ys"}
LABELS = {"sv": "SystemVerilog", "asm": "RISC-V 汇编", "c": "C", "py": "Python", "sh": "Shell", "make": "Makefile",
          "ys": "脚本", "json": "JSON", "text": "文本", "out": "输出"}


def lang_of(name: str) -> str:
    name = name.lower()
    return ALIASES.get(name, name)


def lang_label(name: str, raw: str = "") -> str:
    special = {"v": "Verilog", "sby": "SymbiYosys", "ys": "Yosys 脚本", "cpp": "C++", "ld": "链接脚本", "tcl": "Tcl", "pcf": "引脚约束"}
    return special.get(raw.lower()) or LABELS.get(lang_of(name), name)


def highlight(src: str, lang: str) -> str:
    lexer = LEXERS.get(lang_of(lang))
    if lexer is None:
        return escape(src)
    out, pos = [], 0
    for m in lexer.finditer(src):
        if m.start() > pos:
            out.append(escape(src[pos:m.start()]))
        cls = m.lastgroup.rsplit("_", 1)[1]
        text = m.group()
        lead = len(text) - len(text.lstrip(" \t")) if cls in "kp" else 0
        out.append(escape(text[:lead]) + f'<span class="tk-{cls}">{escape(text[lead:])}</span>')
        pos = m.end()
    out.append(escape(src[pos:]))
    return "".join(out)


TERM_OK = re.compile(r"\bPASS(?:ED)?\b|\bpass(?:ed)?\b|DONE \(PASS|successful|全部通过|✓")
TERM_BAD = re.compile(r"\bFAIL(?:ED)?\b|\bFATAL\b|%Error|\bERROR\b|\berror:|Error:|Assert failed|Counterexample|✗|\bfailed\b")
TERM_WARN = re.compile(r"%Warning|\bwarning:|Warning:")


def term_line(line: str) -> str:
    """Colour one line of captured tool output.  In lines laid out in columns every Chinese character takes exactly two cells."""
    text = escape(line)
    if re.search(r"\S {2,}\S", line) and not re.match(r"\s*(PASS|FAIL) ", line) and re.search(r"[\u2e80-\uffef]", line):
        text = re.sub(r"[\u2e80-\uffef]+", lambda m: f'<span class="cj">{m.group()}</span>', text)
    if TERM_BAD.search(line):
        return f'<span class="bad">{text}</span>'
    if TERM_OK.search(line):
        return f'<span class="ok">{text}</span>'
    if TERM_WARN.search(line):
        return f'<span class="warnl">{text}</span>'
    return text
