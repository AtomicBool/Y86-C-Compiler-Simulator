
irmovl $0x100, %esp

# 准备测试数据
irmovl $10, %eax
irmovl $20, %ebx

# 连续压栈
pushl %eax
pushl %ebx

# 清空寄存器，避免误以为数据还在寄存器里
irmovl $0, %eax
irmovl $0, %ebx

# 弹栈，注意先进后出
popl %ecx
popl %edx

halt