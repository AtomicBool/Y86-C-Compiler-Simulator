
def format_raw(input_file="./output/output.raw",
               output_file="./output/program.bin"):
    byte_list = []

    with open(input_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            if not line or ":" not in line:
                continue

            # 取冒号后面的机器码
            machine_code = line.split(":", 1)[1].strip()

            if not machine_code:
                continue

            # 每两个十六进制字符作为一个字节
            if len(machine_code) % 2 != 0:
                raise ValueError(f"机器码长度不是偶数: {line}")

            byte_list.extend(
                machine_code[i:i + 2]
                for i in range(0, len(machine_code), 2)
            )

    with open(output_file, "w", encoding="utf-8") as f:
        f.write("v2.0 raw\n")

        for i in range(0, len(byte_list), 16):
            f.write(" ".join(byte_list[i:i + 16]) + "\n")


if __name__ == "__main__":
    format_raw()
    print("格式转换完成")
