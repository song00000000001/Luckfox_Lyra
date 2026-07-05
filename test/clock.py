import smbus
import time
import os

# ================= 配置 =================
I2C_BUS = 2           
PCF8563_ADDR = 0x51   # 7位 I2C 地址 (0xA2 >> 1) [cite: 92]

# 寄存器地址定义 [cite: 212]
REG_SEC   = 0x02
REG_MIN   = 0x03
REG_HOUR  = 0x04
REG_DAY   = 0x05
REG_WEEK  = 0x06
REG_MONTH = 0x07
REG_YEAR  = 0x08
# =======================================

def bcd_to_dec(bcd):
    """ BCD 格式转十进制 """
    return (bcd // 16) * 10 + (bcd % 16)

def dec_to_bcd(dec):
    """ 十进制转 BCD 格式 [cite: 606] """
    return (dec // 10 * 16) + (dec % 10)

def read_pcf8563_time():
    """ 从 RTC 模块读取时间 [cite: 187] """
    try:
        bus = smbus.SMBus(I2C_BUS)
        # 连续读取 7 个字节（秒到年）[cite: 186]
        data = bus.read_i2c_block_data(PCF8563_ADDR, REG_SEC, 7)
        bus.close()

        # 解析数据 [cite: 212]
        vl_flag = (data[0] & 0x80) >> 7  # VL位：1表示电压过低/数据无效 [cite: 229]
        second = bcd_to_dec(data[0] & 0x7F)
        minute = bcd_to_dec(data[1] & 0x7F)
        hour   = bcd_to_dec(data[2] & 0x3F)
        day    = bcd_to_dec(data[3] & 0x3F)
        weekday = data[4] & 0x07
        month  = bcd_to_dec(data[5] & 0x1F)
        century = (data[5] & 0x80) >> 7  # C=0: 20xx, C=1: 19xx [cite: 242]
        year   = bcd_to_dec(data[6])

        full_year = (1900 if century == 1 else 2000) + year
        time_str = f"{full_year}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}"
        
        return {"valid": vl_flag == 0, "time_str": time_str}
    except Exception as e:
        return {"error": str(e)}

def write_pcf8563_time(y, m, d, hh, mm, ss, week):
    """ 写入时间到 RTC [cite: 606] """
    try:
        bus = smbus.SMBus(I2C_BUS)
        
        # 准备 BCD 数据 [cite: 212]
        # 注意：写入秒寄存器会自动清除 VL 标志 [cite: 199]
        data = [0] * 7
        data[0] = dec_to_bcd(ss)        # 02H: 秒
        data[1] = dec_to_bcd(mm)        # 03H: 分
        data[2] = dec_to_bcd(hh)        # 04H: 时
        data[3] = dec_to_bcd(d)         # 05H: 日
        data[4] = week & 0x07           # 06H: 星期 (非BCD) [cite: 238]
        
        # 07H: 月份 + 世纪位 [cite: 242]
        century_bit = 0x80 if y < 2000 else 0x00
        data[5] = dec_to_bcd(m) | century_bit
        
        # 08H: 年份 (取后两位) [cite: 247]
        data[6] = dec_to_bcd(y % 100)

        # 执行写入操作 [cite: 369]
        bus.write_i2c_block_data(PCF8563_ADDR, REG_SEC, data)
        bus.close()
        print(f"[OK] Time set to: {y}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}:{ss:02d}")
        return True
    except Exception as e:
        print(f"[Error] Failed to write time: {e}")
        return False

def menu():
    print("\n--- PCF8563 RTC Tool ---")
    print("1. Read RTC Time")
    print("2. Set RTC Time (Manual Input)")
    print("3. Sync RTC to System Time (OS -> RTC)")
    print("q. Quit")
    return input("Select an option: ")

if __name__ == "__main__":
    while True:
        choice = menu()
        
        if choice == '1':
            res = read_pcf8563_time()
            if "error" in res:
                print(f"[!] I2C Error: {res['error']}")
            else:
                status = "Valid" if res["valid"] else "INVALID/Battery Lost"
                print(f"RTC Time: {res['time_str']} [{status}]")

        elif choice == '2':
            print("Format: YYYY MM DD HH MM SS WEEK(0-6, 0=Sun)")
            inp = input("Enter time (e.g., 2026 01 16 18 30 00 5): ")
            try:
                parts = [int(x) for x in inp.split()]
                if len(parts) == 7:
                    write_pcf8563_time(*parts)
                else:
                    print("Invalid format!")
            except ValueError:
                print("Please enter numbers only.")

        elif choice == '3':
            # 获取当前 Linux 系统时间
            t = time.localtime()
            # week: Python 0=Mon, PCF8563 0=Sun. 简单转换: (t.tm_wday + 1) % 7 [cite: 240]
            w = (t.tm_wday + 1) % 7
            write_pcf8563_time(t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, w)

        elif choice == 'q':
            break