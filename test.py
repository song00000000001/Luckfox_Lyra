#!/usr/bin/python3
import os
import sys
import time

try:
    from periphery import Serial
except ImportError:
    sys.exit(1)

# ================= 配置 =================
UART_DEV = "/dev/ttyS1"
BAUD_RATE = 115200 
LOG_FILE = "test.txt"
# =======================================

def main():
    try:
        # 打开串口
        with Serial(UART_DEV, baudrate=BAUD_RATE, databits=8, parity="none", stopbits=1, xonxoff=False, rtscts=False) as serial:
            
            # 以追加模式打开文件
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                
                # 1. 启动时的分隔处理：
                # 先写入两个空行，把这次的记录和上次的隔开
                f.write("\n\n")
                # 写入本次启动的系统标记（可选，方便排查）
                start_ts = time.strftime('%Y-%m-%d %H:%M:%S')
                f.write(f"--- System Boot / Logger Start: {start_ts} ---\n")
                f.flush()

                # 2. 定义缓冲区 (用于处理半截数据)
                data_buffer = b""

                while True:
                    try:
                        # 读取数据，超时设为 0.1 秒
                        # 这样既不会死等，也能及时响应
                        raw_data = serial.read(1024, 0.1)
                        
                        if raw_data:
                            # 将新收到的数据拼接到缓冲区末尾
                            data_buffer += raw_data
                            
                            # 检查缓冲区里是否有换行符 (一条完整消息的标志)
                            if b'\n' in data_buffer:
                                # 按换行符切割数据
                                lines = data_buffer.split(b'\n')
                                
                                # lines列表的最后一个元素是剩余未完成的数据（或者空字节）
                                # 我们把它留回缓冲区，等待下次拼接
                                data_buffer = lines[-1]
                                
                                # 处理前面完整的每一行
                                for line in lines[:-1]:
                                    # 解码为字符串，忽略解码错误（防止乱码导致程序崩溃）
                                    line_str = line.decode('utf-8', 'ignore').strip()
                                    
                                    # 只有非空行才记录
                                    if line_str:
                                        # 获取当前时间
                                        ts = time.strftime('[%Y-%m-%d %H:%M:%S]')
                                        # 格式化写入：时间戳 + 空格 + 消息 + 换行
                                        f.write(f"{ts} {line_str}\n")
                                
                                # 立即刷新写入磁盘
                                f.flush()
                                os.fsync(f.fileno())

                    except KeyboardInterrupt:
                        raise
                    except Exception:
                        # 遇到读取错误短暂休眠，防止CPU空转
                        time.sleep(1)

    except KeyboardInterrupt:
        pass
    except Exception:
        sys.exit(1)

if __name__ == "__main__":
    main()