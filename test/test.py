#!/usr/bin/python3
import os
import sys
import time
import smbus
from datetime import datetime
from periphery import Serial

# ================= 配置 =================
I2C_BUS = 0           
PCF8563_ADDR = 0x51   
UART_DEV = "/dev/ttyS1"
BAUD_RATE = 115200 
LOG_DIR = "log"
MAX_RETRIES = 2      # 重试次数限制 

# LED 配置 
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
    return (bcd // 16) * 10 + (bcd % 16)

def get_rtc_time():
    """读取 RTC 时间，忽略 VL 校验 """
    try:
        bus = smbus.SMBus(I2C_BUS)
        # 读取秒到年寄存器 
        data = bus.read_i2c_block_data(PCF8563_ADDR, 0x02, 7)
        bus.close()
        
        # 直接解析数据，不再因为 VL=1 返回 None 
        ss = bcd_to_dec(data[0] & 0x7F)
        mm = bcd_to_dec(data[1] & 0x7F)
        hh = bcd_to_dec(data[2] & 0x3F)
        dd = bcd_to_dec(data[3] & 0x3F)
        month = bcd_to_dec(data[5] & 0x1F)
        year = bcd_to_dec(data[6]) + (1900 if (data[5] & 0x80) else 2000)
        
        # 简单校验年份是否在合理范围 
        if year < 1971: return None, "Invalid Year"
        return f"{year}-{month:02d}-{dd:02d} {hh:02d}:{mm:02d}:{ss:02d}", None
    except Exception as e:
        return None, str(e)

def sync_system_clock():
    """同步系统时钟 """
    print(f"[System] Attempting RTC sync (Max retries: {MAX_RETRIES})...")
    for i in range(MAX_RETRIES):
        rtc_time, error = get_rtc_time()
        if rtc_time:
            os.system(f'date -s "{rtc_time}"')
            print(f"[OK] Time synced from RTC: {rtc_time}")
            return True
        print(f"[!] Retry {i+1}/{MAX_RETRIES}: {error}")
        time.sleep(2)
    print("[Warning] RTC sync failed. Using system time.")
    return False

def get_unique_log_path():
    base_name = time.strftime("%Y_%m_%d_%H_%M_%S")
    full_path = os.path.join(LOG_DIR, f"{base_name}.txt")
    counter = 1
    while os.path.exists(full_path):
        full_path = os.path.join(LOG_DIR, f"{base_name}({counter}).txt")
        counter += 1
    return full_path


def main():
    os.makedirs(LOG_DIR, exist_ok=True)
    
    # 初始化 LED 
    if os.path.exists(LED_TRIGGER):
        try:
            with open(LED_TRIGGER, "w") as f: f.write("none")
        except: pass

    sync_system_clock()

    # 为减小刷盘频率,降低sd卡写入延时,定义计数器
    msg_count = 0
    last_sync_time = time.time()

    # 打开串口
    serial_inst = None
    while serial_inst is None:
        try:
            serial_inst = Serial(UART_DEV, baudrate=BAUD_RATE, databits=8, parity="none", stopbits=1, xonxoff=False, rtscts=False)
        except:
            time.sleep(1)

    with serial_inst as serial:
        log_file_path = get_unique_log_path()
        set_led(1)
        
        try:
            with open(log_file_path, 'a', encoding='utf-8') as f:
                # 修复：使用单反斜杠 \n 进行换行 
                f.write(f"Logger Session Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}\n")
                f.write("-" * 50 + "\n")
                f.flush()
                
                data_buffer = b""
                while True:
                    raw_data = serial.read(1024, 0.005)
                    if raw_data:
                        data_buffer += raw_data
                        # 修复：正确检测换行符 
                        if b'\n' in data_buffer:
                            lines = data_buffer.split(b'\n')
                            data_buffer = lines[-1]
                            for line in lines[:-1]:
                                line_str = line.decode('utf-8', 'ignore').strip()
                                if line_str:
                                    # 毫秒级时间戳 
                                    ts = datetime.now().strftime('[%H:%M:%S.%f')[:-3] + "]" 
                                    f.write(f"{ts} {line_str}\n")

                            # 在写入文件后
                            f.flush()
                            msg_count += 1
                            # 检查是否满足同步条件
                            # 高频时,每20条数据物理写一次盘;低频时,每1秒物理写一次盘
                            current_time = time.time()
                            if msg_count >= 20 or (current_time - last_sync_time) >= 1.0: 
                                os.fsync(f.fileno())
                                msg_count = 0
                                last_sync_time = current_time
                            
        except KeyboardInterrupt:
            print("Exit.")
        finally:
            set_led(0)

if __name__ == "__main__":
    main()