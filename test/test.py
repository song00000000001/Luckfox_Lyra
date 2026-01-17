#!/usr/bin/python3
import os
import sys
import time
import smbus
from datetime import datetime
from periphery import Serial

# ================= 配置 =================
I2C_BUS = 0           # Luckfox Omni3576 I2C总线 [cite: 61]
PCF8563_ADDR = 0x51   # PCF8563 7位地址 [cite: 92]
UART_DEV = "/dev/ttyS1"
BAUD_RATE = 115200 
LOG_DIR = "log"
MAX_RETRIES = 15      # 最大尝试次数 

# LED 控制文件路径 
LED_DIR = "/sys/class/leds/work-led"
LED_BRIGHTNESS = os.path.join(LED_DIR, "brightness")
LED_TRIGGER = os.path.join(LED_DIR, "trigger")

# ================= 工具函数 =================

def set_led(status):
    """控制 LED 亮灭 """
    try:
        with open(LED_BRIGHTNESS, "w") as f:
            f.write(str(status))
    except:
        pass

def bcd_to_dec(bcd):
    """BCD 格式转十进制 """
    return (bcd // 16) * 10 + (bcd % 16)

def get_rtc_time():
    """ 从 PCF8563 读取时间，不再检查 VL 标志  """
    try:
        bus = smbus.SMBus(I2C_BUS)
        # 读取秒到年共 7 个寄存器 
        data = bus.read_i2c_block_data(PCF8563_ADDR, 0x02, 7)
        bus.close()

        # 解析 BCD 数据 
        ss = bcd_to_dec(data[0] & 0x7F)
        mm = bcd_to_dec(data[1] & 0x7F)
        hh = bcd_to_dec(data[2] & 0x3F)
        dd = bcd_to_dec(data[3] & 0x3F)
        month = bcd_to_dec(data[5] & 0x1F)
        century = (data[5] & 0x80) >> 7  # 0: 20xx, 1: 19xx
        year = bcd_to_dec(data[6])
        full_year = (1900 if century == 1 else 2000) + year
        
        # 返回格式化后的时间字符串 
        return f"{full_year}-{month:02d}-{dd:02d} {hh:02d}:{mm:02d}:{ss:02d}", None
    except Exception as e:
        return None, str(e)

def sync_system_clock():
    """ 同步系统时钟，带重试限制  """
    print(f"[System] Starting RTC sync (Retries: {MAX_RETRIES})...")
    for i in range(MAX_RETRIES):
        rtc_time, error = get_rtc_time()
        if rtc_time:
            # 只要读取成功，不论 VL 状态，直接同步 
            os.system(f'date -s "{rtc_time}"')
            print(f"[OK] System clock synchronized to RTC: {rtc_time}")
            return True
        else:
            print(f"[!] Sync attempt {i+1} failed: {error}")
            time.sleep(1)
    
    print("[Warning] Failed to sync RTC after retries. Starting with current system time.")
    return False

def get_unique_log_path():
    """ 生成带时间戳的唯一文件名  """
    base_name = time.strftime("%Y_%m_%d_%H_%M_%S")
    full_path = os.path.join(LOG_DIR, f"{base_name}.txt")
    counter = 1
    while os.path.exists(full_path):
        full_path = os.path.join(LOG_DIR, f"{base_name}({counter}).txt")
        counter += 1
    return full_path

def main():
    # 1. 确保日志目录存在 
    os.makedirs(LOG_DIR, exist_ok=True)

    # 2. LED 状态准备
    if os.path.exists(LED_TRIGGER):
        try:
            with open(LED_TRIGGER, "w") as f: f.write("none")
        except: pass

    # 3. 尝试从外置时钟同步时间 (不管 VL 状态) 
    sync_system_clock()

    # 4. 打开串口
    serial_inst = None
    while serial_inst is None:
        try:
            serial_inst = Serial(UART_DEV, baudrate=BAUD_RATE, databits=8, parity="none", stopbits=1, xonxoff=False, rtscts=False)
        except:
            time.sleep(1)

    with serial_inst as serial:
        log_file_path = get_unique_log_path()
        set_led(1)  # 点亮 LED 表示开始记录 
        
        print(f"[OK] Logger started. Path: {log_file_path}")

        try:
            with open(log_file_path, 'a', encoding='utf-8') as f:
                # 写入启动标记（含毫秒） 
                f.write(f"Logger Session Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}\\n")
                f.write("-" * 50 + "\\n")
                f.flush()

                data_buffer = b""
                while True:
                    try:
                        # 读取串口数据 
                        raw_data = serial.read(1024, 0.05)
                        if raw_data:
                            data_buffer += raw_data
                            if b'\\n' in data_buffer:
                                lines = data_buffer.split(b'\\n')
                                data_buffer = lines[-1]
                                for line in lines[:-1]:
                                    line_str = line.decode('utf-8', 'ignore').strip()
                                    if line_str:
                                        # 毫秒级记录：[%H:%M:%S.xxx] 
                                        ts = datetime.now().strftime('[%H:%M:%S.%f')[:-3] + "]"
                                        f.write(f"{ts} {line_str}\\n")
                                
                                # 强制刷盘防止掉电丢失数据 
                                f.flush()
                                os.fsync(f.fileno())
                    except Exception:
                        time.sleep(1)
        except KeyboardInterrupt:
            print("\\nExit by user.")
        finally:
            set_led(0) # 退出时关闭 LED 

if __name__ == "__main__":
    main()