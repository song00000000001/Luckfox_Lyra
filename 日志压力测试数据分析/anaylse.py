import pandas as pd
import re
from datetime import datetime
import matplotlib.pyplot as plt

def analyze_log(file_path):
    # 解析日志
    data = []
    log_pattern = re.compile(r"\[(\d{2}:\d{2}:\d{2}\.\d{3})\] (.*)")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            match = log_pattern.match(line)
            if match:
                ts = datetime.strptime(match.group(1), "%H:%M:%S.%f")
                data.append({'timestamp': ts, 'length': len(match.group(2))})
    
    df = pd.DataFrame(data)
    df['time_diff'] = df['timestamp'].diff().dt.total_seconds() * 1000
    df['time_sec'] = (df['timestamp'] - df['timestamp'].iloc[0]).dt.total_seconds()
    
    # 计算统计信息
    print(f"最大接收频率: {1000/df['time_diff'].min():.2f} Hz")
    print(f"平均稳定间隔: {df[df['time_diff'] < 500]['time_diff'].mean():.2f} ms")
    
    # 绘图
    plt.figure(figsize=(10, 6))
    plt.plot(df['time_sec'], df['time_diff'], '.')
    plt.title("Message Intervals (ms)")
    plt.xlabel("Time (s)")
    plt.ylabel("Interval (ms)")
    plt.savefig("analysis_plot.png")

analyze_log("2026_01_17_18_19_21.txt")