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
    float pi = 3.14159;
    float r = 2.0;
    char ch = 'A';

    printf("========== TEST START ==========\n");

    // 2. 基础输出与类型测试
    printf("Char test: %c\n", ch);
    printf("Float init: %f\n", pi);

    // 3. 表达式求值 (混合运算)
    int sum = a + b * 2; // 应该等于 50
    printf("Math test (10 + 20 * 2): %d\n", sum);

    float area = pi * r * r; // 圆面积
    printf("Float math (3.14159 * 2.0^2): %f\n", area);

    // 4. If-Else 控制流测试
    if (sum > 40) {
        printf("If-Else Check: sum > 40 is TRUE (Correct)\n");
    } else {
        printf("If-Else Check: sum > 40 is FALSE (Wrong)\n");
    }
    if (a == 20) {
         printf("If-Else Check 2: a == 20 is TRUE (Wrong)\n");
    } else {
         printf("If-Else Check 2: a == 20 is FALSE (Correct)\n");
    }

    // 5. While 循环测试
    printf("\n--- While Loop (0 to 2) ---\n");
    int i = 0;
    while (i < 3) {
        printf("While i = %d\n", i);
        i = i + 1;
    }

    // 6. For 循环测试
    printf("\n--- For Loop (5 to 3) ---\n");
    int j;
    for (j = 5; j >= 3; j = j - 1) {
        printf("For j = %d\n", j);
    }
    
    // 7. 递归函数测试
    printf("\n--- Recursion Test ---\n");
    int n = 6;
    int result = fib(n);    // 计算 Fib(6): 0, 1, 1, 2, 3, 5, 8
    printf("Fibonacci(%d) = %d\n", n, result);

    // 8. 其他数据类型测试
    short s = 100;
    long int big_num = 123456789;
    double d = 3.14159;
    long double ld = 123.456;

    printf("Short: %d\n", s);
    printf("Long Int: %ld\n", big_num);
    printf("Double: %lf\n", d);
    printf("Long Double: %lf\n", ld); 
    printf("========== TEST END ==========\n");
    return 0;
}
