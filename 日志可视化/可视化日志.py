import re
import sys
import tkinter as tk
from tkinter import filedialog
from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich import box

# 初始化 Rich 控制台
console = Console()

def get_category_style(message):
    """根据消息内容判断所属单元并返回图标和样式"""
    msg_lower = message.lower()
    
    if "yaw" in msg_lower:
        return "🔄 YAW", "magenta"
    elif any(x in msg_lower for x in ["fire", "igniter", "deliver", "dart", "shoot"]):
        return "🔥 LAUNCH", "red"
    elif "loader" in msg_lower:
        return "📦 LOADER", "blue"
    elif "dr16" in msg_lower or "switch" in msg_lower:
        return "🎮 CTRL", "cyan"
    elif "sys_" in msg_lower or "system" in msg_lower:
        return "⚙️ SYS", "green"
    else:
        return "📝 GEN", "white"

def highlight_values(text):
    """高亮文本中的关键数值和状态变化"""
    # 高亮状态切换 (A -> B)
    text = re.sub(r'([A-Z0-9_]+)\s->\s([A-Z0-9_]+)', r'[bold cyan]\1[/] → [bold green]\2[/]', text)
    # 高亮数值 (比如 motor angle)
    text = re.sub(r'(-?\d+\.\d+)', r'[bold yellow]\1[/]', text)
    # 高亮16进制
    text = re.sub(r'(0x[0-9A-F]+)', r'[bold orange1]\1[/]', text)
    # 高亮特定开关状态
    text = re.sub(r'(S1|S2)=([A-Z]+)', r'[italic]\1[/]=[bold magenta]\2[/]', text)
    return text

def parse_log_line(line):
    # 正则匹配: [时间] [等级] 消息
    match = re.search(r'^\[([\d:.]+)\]\s\[(INFO|WARN|ERROR)\]\s(.*)$', line.strip())
    if not match:
        return None
    
    timestamp, level, message = match.groups()
    return timestamp, level, message

def select_file_gui():
    """打开文件选择窗口"""
    # 创建一个隐藏的主窗口，防止弹出一个空的 tk 界面
    root = tk.Tk()
    root.withdraw()
    
    file_path = filedialog.askopenfilename(
        title="请选择日志文件 (Select Log File)",
        filetypes=[("Log Files", "*.txt *.log"), ("All Files", "*.*")]
    )
    return file_path

def process_log_file(filename):
    table = Table(title=f"🤖 Robot Log Analysis: {filename}", box=box.ROUNDED, header_style="bold white on black")
    
    table.add_column("Time", style="dim", width=12)
    table.add_column("Lvl", justify="center", width=6)
    table.add_column("Unit", justify="center", width=10)
    table.add_column("Message", ratio=1)

    row_count = 0
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            for line in f:
                # 跳过分隔符行
                if "---" in line or "Logger Session" in line:
                    continue
                
                parsed = parse_log_line(line)
                if not parsed:
                    continue
                
                timestamp, level, message = parsed
                row_count += 1
                
                # 等级样式
                level_style = "green"
                if level == "WARN":
                    level_style = "yellow"
                elif level == "ERROR":
                    level_style = "bold white on red"

                # 单元分类
                category_icon, category_color = get_category_style(message)

                # 消息内容美化
                formatted_message = highlight_values(message)
                
                table.add_row(
                    timestamp,
                    Text(level, style=level_style),
                    Text(category_icon, style=category_color),
                    formatted_message
                )

        console.print(table)
        console.print(f"\n[bold green]✔ 解析完成![/bold green] 共处理了 {row_count} 行日志。")
        
    except FileNotFoundError:
        console.print("[bold red]❌ 错误:[/bold red] 找不到文件。")
    except Exception as e:
        console.print(f"[bold red]❌ 发生错误:[/bold red] {str(e)}")

if __name__ == "__main__":
    # 1. 打开弹窗选择文件
    selected_file = select_file_gui()
    
    # 2. 如果用户选择了文件（没有点取消）
    if selected_file:
        console.rule("[bold blue]开始解析[/bold blue]")
        process_log_file(selected_file)
    else:
        console.print("[yellow]用户取消了文件选择。[/yellow]")

    # 3. 防止直接双击运行时窗口瞬间关闭
    input("\n按回车键退出...")