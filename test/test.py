#!/usr/bin/python3
import os
import sys
import time
import smbus
from periphery import Serial

# ================= LED 配置 =================
# 定义 LED 控制文件的路径
LED_DIR = "/sys/class/leds/work-led"
LED_BRIGHTNESS = os.path.join(LED_DIR, "brightness")
LED_TRIGGER = os.path.join(LED_DIR, "trigger")

def init_led():
    """
    初始化 LED：禁用系统触发器(heartbeat等)，移交控制权给用户
    """
    try:
        # 1. 检查是否存在 trigger 文件
        if os.path.exists(LED_TRIGGER):
            with open(LED_TRIGGER, "w") as f:
                f.write("none") # 关键步骤：禁用系统自动控制
        
        # 2. 初始化为熄灭状态
        set_led(0)
        print("[System] LED trigger disabled. Manual control enabled.")
        
    except PermissionError:
        print("错误：LED初始化权限不足，请使用 sudo 运行此脚本")
    except Exception as e:
        print(f"警告：LED初始化失败 - {e}")

def set_led(status):
    """
    控制 LED 亮灭
    :param status: 1 点亮, 0 熄灭
    """
    try:
        with open(LED_BRIGHTNESS, "w") as f:
            f.write(str(status))
    except Exception:
        pass # 忽略运行时的小错误，防止打断主逻辑


# ================= 配置 =================
I2C_BUS = 0           # Luckfox Omni3576 I2C总线 [cite: 61]
PCF8563_ADDR = 0x51   # PCF8563 7位地址 [cite: 92]
UART_DEV = "/dev/ttyS1"
BAUD_RATE = 115200 
LOG_DIR = "log"
# =======================================

def bcd_to_dec(bcd):
    return (bcd // 16) * 10 + (bcd % 16)

def get_rtc_time():
    """ 从 PCF8563 读取时间并检查有效性 """
    print("try to sync system time...")
    try:
        bus = smbus.SMBus(I2C_BUS)
        # 读取秒(02h)到年(08h)共7个寄存器 [cite: 186, 212]
        data = bus.read_i2c_block_data(PCF8563_ADDR, 0x02, 7)
        bus.close()

        vl_flag = (data[0] & 0x80) >> 7  # 电压低/数据无效标志 

        #这里是时钟模块作为时间参考，所以即使模块掉电也继续读取时间。消除标志的方式就是去控制台运行clock.py脚本手动初始化时间即可。
        #if vl_flag == 1:
        #    return None, "Battery lost/Invalid"

        ss = bcd_to_dec(data[0] & 0x7F)
        mm = bcd_to_dec(data[1] & 0x7F)
        hh = bcd_to_dec(data[2] & 0x3F)
        dd = bcd_to_dec(data[3] & 0x3F)
        # data[4] 为星期，此处日志暂不使用
        month = bcd_to_dec(data[5] & 0x1F)
        century = (data[5] & 0x80) >> 7  # 0: 20xx, 1: 19xx [cite: 242]
        year = bcd_to_dec(data[6])
        
        full_year = (1900 if century == 1 else 2000) + year
        
        if full_year < 1970:
            return None, "Time not initialized"
            
        time_str = f"{full_year}-{month:02d}-{dd:02d} {hh:02d}:{mm:02d}:{ss:02d}"
        return time_str, None
    except Exception as e:
        return None, str(e)

def sync_system_clock():
    """ 循环尝试直到成功同步系统时间 """
    print("Checking I2C RTC status...")
    while True:
        rtc_time, error = get_rtc_time()
        if rtc_time:
            # 使用系统命令设置 Linux 时间
            # 格式: date -s "2026-01-16 17:30:00"
            os.system(f'date -s "{rtc_time}"')
            print(f"[OK] System clock synced to RTC: {rtc_time}")
            break
        else:
            # 每隔2秒重试，直到RTC准备好（例如等待外置时钟电池生效或手动初始化）
            print(f"[!] Waiting for valid RTC time: {error}")
            time.sleep(2)

def get_unique_log_path():
    """ 根据当前系统时间生成唯一的日志路径 """
    print("Generating unique log file path...")
    base_name = time.strftime("%Y_%m_%d_%H_%M_%S")
    filename = f"{base_name}.txt"
    full_path = os.path.join(LOG_DIR, filename)
    
    counter = 1
    while os.path.exists(full_path):
        filename = f"{base_name}({counter}).txt"
        full_path = os.path.join(LOG_DIR, filename)
        counter += 1
    return full_path

def main():
    # 0. 首先初始化 LED，夺取控制权
    init_led()

    # 1. 准备工作目录
    os.makedirs(LOG_DIR, exist_ok=True)

    # 2. 同步系统时钟
    sync_system_clock()
    print("System time synchronized. Proceeding to open serial port...")

    # 3. 尝试打开串口
    serial_inst = None
    while serial_inst is None:
        try:
            serial_inst = Serial(UART_DEV, baudrate=BAUD_RATE, databits=8, parity="none", stopbits=1, xonxoff=False, rtscts=False)
        except Exception:
            time.sleep(1)
    print(f"[OK] Serial port {UART_DEV} opened at {BAUD_RATE} baud.")

    with serial_inst as serial:
        # 4. 串口成功后，生成基于同步后时间的日志文件
        log_file_path = get_unique_log_path()
        boot_msg = f"\n--- [UART-LOGGER] System Time Synced. Logging to: {log_file_path} ---\n"
        serial.write(boot_msg.encode('utf-8'))
        print(boot_msg.strip())
        try:
            with open(log_file_path, 'a', encoding='utf-8') as f:
                f.write(f"Logger Session Start: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("-" * 45 + "\n")
                f.flush()
                print(f"[OK] Logging started: {log_file_path}")
                set_led(1)  # 点亮LED表示正在记录日志
                data_buffer = b""

                while True:
                    try:
                        raw_data = serial.read(1024, 0.1)
                        if raw_data:
                            data_buffer += raw_data
                            if b'\n' in data_buffer:
                                lines = data_buffer.split(b'\n')
                                data_buffer = lines[-1]
                                for line in lines[:-1]:
                                    line_str = line.decode('utf-8', 'ignore').strip()
                                    if line_str:
                                        ts = time.strftime('[%H:%M:%S]')
                                        f.write(f"{ts} {line_str}\n")
                                
                                f.flush()
                                os.fsync(f.fileno())
                    except Exception:
                        time.sleep(1)
        except KeyboardInterrupt:
            print("Exit.")
        except Exception as e:
            print(f"Error: {e}")
            set_led(0)  # 熄灭LED表示日志记录结束
            sys.exit(1)

if __name__ == "__main__":
    main()
    set_led(0)  # 熄灭LED表示日志记录结束
