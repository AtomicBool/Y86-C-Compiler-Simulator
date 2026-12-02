int print_number(int number) {
    int divisor = 1;

    // 找到最高位对应的 10 的幂
    while (number / divisor >= 10) {
        divisor = divisor * 10;
    }

    // 从最高位开始输出每一位
    while (divisor > 0) {
        int digit = number / divisor;
        number = number - digit * divisor;

        tout(digit + 48);  // 转换为 ASCII 数字字符
        divisor = divisor / 10;
    }
    return 0;
}

int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    print_number(factorial(5));
    return 0;
}