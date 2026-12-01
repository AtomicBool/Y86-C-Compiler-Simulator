// 定义一个递归函数：计算斐波那契数列
int fib(int n) {
    if (n == 0) {
        return 0;
    }
    if (n == 1) {
        return 1;
    }
    return fib(n - 1) + fib(n - 2);
}

int main() {
    // 1. 变量定义与初始化测试 (int, float, char)
    int a = 10,b = 20;

    int sum = a + b * 2; // 应该等于 50

    // 4. If-Else 控制流测试
    if (sum > 40) {
        sum = 1;
    } else {
        sum = 2;
    }
    if (a == 20) {
        sum = 3;
    } else {
        sum = 4;
    }

    // 5. While 循环测试
    int i = 0;
    while (i < 3) {
        i = i + 1;
    }

    // 6. For 循环测试
    int j;
    for (j = 5; j >= 3; j = j - 1) {
        // code
    }
    
    // 7. 递归函数测试
    int n = 6;
    int result = fib(n);

    return 0;
}
