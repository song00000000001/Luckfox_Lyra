#!/usr/bin/python3
import os
import sys
import time

# 尝试导入 periphery 库，这是 Luckfox Wiki 推荐的库
# 如果报错提示没有该库，请尝试安装: pip3 install python-periphery
try:
    from periphery import Serial
except ImportError:
    print("错误: 未找到 'periphery' 库。")
    print("请确认系统已安装该库，或者使用 'pip3 install python-periphery' 安装。")
    sys.exit(1)

# ================= 配置区域 =================
# 串口设备路径，根据您的描述为 /dev/ttyS1
UART_DEV = "/dev/ttyS1"

# 波特率
# 注意：虽然您在终端用 stty 修改过，但在 Python 中打开串口通常需要重新指定波特率
# 请将此处的 115200 修改为您实际设置的数值 (例如 9600)
BAUD_RATE = 115200 

# 保存数据的文件名 (生成在当前脚本运行的目录下)
LOG_FILE = "uart_data.txt"
# ===========================================

def main():
    print(f"正在打开串口: {UART_DEV} (波特率: {BAUD_RATE})...")
    print(f"接收到的数据将追加保存至: {os.path.abspath(LOG_FILE)}")
    print("按 Ctrl+C 停止程序。\n")

    try:
        # 初始化串口
        #由于您只想接收，这里配置标准参数：8数据位，无校验，1停止位，无流控
        with Serial(UART_DEV, baudrate=BAUD_RATE, databits=8, parity="none", stopbits=1, xonxoff=False, rtscts=False) as serial:
            
            # 以二进制追加模式('ab')打开文件
            # 这样可以原样保存所有数据（包括换行符、不可见字符），最节省空间也最便于后续解码
            with open(LOG_FILE, 'ab') as f:
                while True:
                    try:
                        # 读取数据，设置超时时间为 0.1s 或 1s 均可，避免死等
                        # read(读取字节数, 超时时间)
                        buf = serial.read(1024, 0.5)
                        
                        if buf:
                            # 1. 写入文件
                            f.write(buf)
                            # 2. 立即刷新缓冲区，确保数据真正写入磁盘
                            f.flush()
                            os.fsync(f.fileno())
                            
                            # (可选) 在终端打印收到的字节数，方便调试，不需要可注释掉
                            print(f"[{time.strftime('%H:%M:%S')}] 收到 {len(buf)} 字节数据")
                            
                    except KeyboardInterrupt:
                        raise
                    except Exception as e:
                        print(f"读取或写入出错: {e}")
                        time.sleep(1)

    except KeyboardInterrupt:
        print("\n程序已停止。")
    except Exception as e:
        print(f"\n发生严重错误: {e}")
        # 如果是因为权限问题，提示用户
        if "Permission denied" in str(e):
            print("提示: 可能需要 root 权限，请尝试使用 'sudo python3 uart_dump.py' 运行。")

if __name__ == "__main__":
    main()