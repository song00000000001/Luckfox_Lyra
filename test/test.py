#!/usr/bin/python3
import os
import sys
import time

try:
    from periphery import Serial
except ImportError:
    # 如果缺少库，直接退出
    sys.exit(1)

# ================= 配置 =================
UART_DEV = "/dev/ttyS1"
BAUD_RATE = 115200 
LOG_DIR = "log"  # 日志保存目录
# =======================================

def wait_for_valid_time():
    """ 步骤 1: 等待系统时间有效 (年份 > 1970) """
    print("Waiting for valid system time...")
    while True:
        current_year = time.localtime().tm_year
        if current_year >= 1970:
            print(f"Time synchronized: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            break
        time.sleep(1)

def get_unique_filename(directory):
    """ 步骤 4: 在指定目录下生成唯一的文件名 """
    base_name = time.strftime("%Y_%m_%d_%H_%M_%S")
    filename = f"{base_name}.txt"
    full_path = os.path.join(directory, filename)

    # 如果文件已存在，模拟 Windows 增加 (1), (2)...
    counter = 1
    while os.path.exists(filename):
        filename = f"{base_name}({counter}).txt"
        full_path = os.path.join(directory, filename)
        counter += 1
    return full_path

def main():
    # 0. 确保日志目录存在
    # exist_ok=True 表示如果文件夹已存在，不会报错
    os.makedirs(LOG_DIR, exist_ok=True)

    # 1. 等待时间准备就绪
    wait_for_valid_time()

    # 2. 尝试打开串口，直到成功
    serial_inst = None
    print(f"Connecting to {UART_DEV}...")
    while serial_inst is None:
        try:
            # 这里的参数参考了 Luckfox Wiki 推荐的 periphery 配置 [cite: 4]
            serial_inst = Serial(UART_DEV, baudrate=BAUD_RATE, databits=8, parity="none", stopbits=1, xonxoff=False, rtscts=False)
        except Exception as e:
            # 串口可能还在被系统占用或驱动未载入
            time.sleep(1)
    print(f"{UART_DEV} connected.")

    # 使用上下文管理器确保串口正常关闭
    with serial_inst as serial:
        # 3. 串口打开成功后，发送调试信息
        boot_msg = f"[UART-LOGGER] Python Service Started at {time.strftime('%Y-%m-%d %H:%M:%S')} \n\r"
        serial.write(boot_msg.encode('utf-8')) # [cite: 4]

        # 4. 获取完整的文件路径
        log_file_path = get_unique_filename(LOG_DIR)
        
        try:
            with open(log_file_path, 'w', encoding='utf-8') as f:
                # 写入开头标记
                f.write(f"Log Start Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("-" * 40 + "\n")
                f.flush()

                data_buffer = b""

                while True:
                    try:
                        # 读取串口数据 [cite: 4]
                        raw_data = serial.read(1024, 0.1)
                        
                        if raw_data:
                            data_buffer += raw_data
                            
                            if b'\n' in data_buffer:
                                lines = data_buffer.split(b'\n')
                                data_buffer = lines[-1]
                                
                                for line in lines[:-1]:
                                    line_str = line.decode('utf-8', 'ignore').strip()
                                    if line_str:
                                        # 获取当前记录时间
                                        ts = time.strftime('[%Y-%m-%d %H:%M:%S]')
                                        f.write(f"{ts} {line_str}\n")
                                
                                # 立即刷新写入磁盘，防止掉电丢失
                                f.flush()
                                os.fsync(f.fileno())

                    except KeyboardInterrupt:
                        raise
                    except Exception:
                        time.sleep(1)

        except KeyboardInterrupt:
            stop_msg = f"[UART-LOGGER] Python Service Stopped at {time.strftime('%Y-%m-%d %H:%M:%S')} \n\r"
            serial.write(stop_msg.encode('utf-8')) # [cite: 4]
            print("\nStopped by user.")

        except Exception as e:
            print(f"File Error: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()