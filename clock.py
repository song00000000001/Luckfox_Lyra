import smbus
import time

# ================= 配置 =================
I2C_BUS = 0           # Luckfox Omni3576 通常使用 i2c-0 [cite: 58, 62]
PCF8563_ADDR = 0x51   # 7位 I2C 地址 (对应 8位地址 0xA2/0xA3) 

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

def read_pcf8563_time():
    """ 从 RTC 模块读取完整时间 """
    try:
        bus = smbus.SMBus(I2C_BUS)
        
        # 连续读取 7 个字节（从秒到年）
        # 使用 read_i2c_block_data 确保读取时数据被锁存，避免进位误差 
        data = bus.read_i2c_block_data(PCF8563_ADDR, REG_SEC, 7)
        bus.close()

        # 1. 秒与低电压检测 
        vl_flag = (data[0] & 0x80) >> 7  # 1表示不保证时间准确
        second = bcd_to_dec(data[0] & 0x7F)

        # 2. 分钟 [cite: 232]
        minute = bcd_to_dec(data[1] & 0x7F)

        # 3. 小时 
        hour = bcd_to_dec(data[2] & 0x3F)

        # 4. 日期 [cite: 236]
        day = bcd_to_dec(data[3] & 0x3F)

        # 5. 星期 [cite: 238]
        weekday = data[4] & 0x07  # 星期不是 BCD 格式

        # 6. 月份与世纪 [cite: 242, 243]
        century = (data[5] & 0x80) >> 7  # C=0: 20xx, C=1: 19xx
        month = bcd_to_dec(data[5] & 0x1F)

        # 7. 年份 [cite: 247]
        year_short = bcd_to_dec(data[6])
        year_full = (1900 if century == 1 else 2000) + year_short

        return {
            "valid": vl_flag == 0,
            "time_str": f"{year_full}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}",
            "raw": {
                "year": year_full, "month": month, "day": day,
                "hour": hour, "minute": minute, "second": second
            }
        }
    except Exception as e:
        print(f"I2C Read Error: {e}")
        return None

if __name__ == "__main__":
    print(f"Starting PCF8563 Test on I2C bus {I2C_BUS}...")
    
    while True:
        result = read_pcf8563_time()
        
        if result:
            if not result["valid"]:
                print("[!] Warning: VL Flag is 1! RTC time might be invalid (Battery lost).")
            
            print(f"RTC Current Time: {result['time_str']}")
        else:
            print("[!] Could not communicate with PCF8563. Check wiring!")
            
        time.sleep(1)