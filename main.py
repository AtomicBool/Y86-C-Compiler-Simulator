
from compiler import Assembler, SimpleCompiler
from formatter import format_raw
import os

# 读取 C 源文件
with open("./program.c", "r", encoding="utf-8") as f:
    s = f.read().strip()

# 如果是False即编译手写的asm不更新asm
compile_asm = True

# 确保 output 目录存在
os.makedirs("output", exist_ok=True)

# 编译 C -> ASM
if compile_asm:
    c = SimpleCompiler()
    asm = c.compile(s)

    with open("./output/output.asm", "w", encoding="utf-8") as f:
        f.write("\n".join(asm))

# 直接打开asm
else:
    with open("./output/output.asm", "r", encoding="utf-8") as f:
        asm = f.readlines()

a = Assembler()
raw_out = a.assemble(asm)
with open("./output/output.raw", "w", encoding="utf-8") as f:
    f.write(raw_out)

format_raw()

print("处理完成！")
