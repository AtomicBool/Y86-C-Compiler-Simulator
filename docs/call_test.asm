irmovl $0x100, %esp

# 设置初始数据
irmovl $10, %eax

# 调用函数
call test_func

# 函数返回后执行
irmovl $20, %ebx
halt

# 测试函数
test_func:
    irmovl $30, %ecx
    irmovl $40, %edx
    ret
