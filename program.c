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
    int n = 5;
    int result = fib(n);

    return 0;
}
