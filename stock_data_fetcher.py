import baostock as bs
import pandas as pd
import os
import matplotlib.pyplot as plt
import glob

# 创建保存文件的文件夹
data_folder = '数据文件'
chart_folder = '图表文件'

# 确保文件夹存在
if not os.path.exists(data_folder):
    os.makedirs(data_folder)
if not os.path.exists(chart_folder):
    os.makedirs(chart_folder)

# 确保中文显示正常
plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号

def get_stock_name(stock_code):
    """根据股票代码获取中文名称"""
    rs = bs.query_stock_basic(code=stock_code)
    if rs.error_code == '0' and rs.next():
        return rs.get_row_data()[1]  # 返回股票名称
    return stock_code  # 如果获取失败，返回股票代码

def get_stock_data(stock_code='sh.600519', start_date='2020-01-01', end_date=''):
    """
    获取指定股票代码的历史数据
    
    参数:
    stock_code: 股票代码，如 'sh.600519'（贵州茅台）
    start_date: 开始日期，格式为 'YYYY-MM-DD'
    end_date: 结束日期，格式为 'YYYY-MM-DD'，空字符串表示取最近一个交易日
    
    返回:
    DataFrame: 包含股票历史数据的数据框
    """
    # 登录系统
    lg = bs.login()
    # 打印登录返回信息
    print(f'登录状态: {lg.error_code} {lg.error_msg}')
    
    # 获取指定股票代码的历史数据
    rs = bs.query_history_k_data_plus(
        stock_code,
        "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,isST",
        start_date=start_date,
        end_date=end_date,  # 空字符串表示取最近一个交易日
        frequency="d",  # 日k线
        adjustflag="3"  # 复权类型，3表示前复权
    )
    
    print(f'查询历史K线数据状态: {rs.error_code} {rs.error_msg}')
    
    # 打印结果集
    data_list = []
    while (rs.error_code == '0') & rs.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(rs.get_row_data())
    
    # 如果有数据，保存到DataFrame并导出到CSV
    if data_list:
        result = pd.DataFrame(data_list, columns=rs.fields)
        
        # 将数值列转换为float类型
        numeric_columns = ['open', 'high', 'low', 'close', 'preclose', 'volume', 'amount', 'turn', 'pctChg']
        for col in numeric_columns:
            result[col] = pd.to_numeric(result[col], errors='coerce')
        
        # 获取股票名称
        stock_name = get_stock_name(stock_code)
        
        # 格式化日期范围文本
        end_date_text = end_date if end_date else '至今'
        
        # 保存数据到CSV文件
        csv_file = os.path.join(data_folder, f'{stock_name}_{start_date}_{end_date_text}_历史数据.csv')
        result.to_csv(csv_file, index=False, encoding='utf-8-sig')
        print(f'数据已保存到: {os.path.abspath(csv_file)}')
        
        # 简单的数据统计
        print('\n数据统计信息:')
        print(f'股票代码: {stock_code}')
        print(f'股票名称: {stock_name}')
        print(f'数据条数: {len(result)}')
        print(f'时间范围: {result["date"].min()} 至 {result["date"].max()}')
        print(f'收盘价统计:')
        print(result["close"].describe())
        
        # 绘制收盘价走势图
        plt.figure(figsize=(12, 6))
        plt.plot(result['date'], result['close'], 'r-', label='收盘价')
        plt.title(f'{stock_name}{start_date}至{end_date_text}收盘价走势')
        plt.xlabel('日期')
        plt.ylabel('收盘价(元)')
        plt.grid(True)
        plt.legend()
        
        # 为了避免x轴标签过密，只显示部分日期
        if len(result) > 60:
            plt.xticks(result['date'][::30])
        plt.tight_layout()
        
        # 保存图表
        chart_file = os.path.join(chart_folder, f'{stock_name}_{start_date}_{end_date_text}_收盘价走势图.png')
        plt.savefig(chart_file)
        print(f'走势图已保存到: {chart_file}')
        
        # 显示图表
        plt.show()
        
        return result
    else:
        print('未获取到数据')
        return None

# 主函数
if __name__ == '__main__':
    try:
        # 用户可以在这里修改股票代码和日期范围
        # 示例1: 获取贵州茅台(默认)的数据
        # df = get_stock_data()
        
        # 示例2: 获取中国平安的数据
        # df = get_stock_data(stock_code='sh.601318', start_date='2021-01-01')
        
        # 示例3: 获取腾讯控股的数据(港股)
        # df = get_stock_data(stock_code='hk.00700', start_date='2019-01-01', end_date='2022-12-31')
        
        # 交互式获取股票代码和日期范围
        stock_code = input("请输入股票代码(如 'sh.600519'): ")
        start_date = input("请输入开始日期(格式: 'YYYY-MM-DD'): ")
        end_date = input("请输入结束日期(格式: 'YYYY-MM-DD', 直接回车表示至今): ")
        df = get_stock_data(stock_code=stock_code, start_date=start_date, end_date=end_date)
        
    except Exception as e:
        print(f'发生错误: {str(e)}')
    finally:
        # 登出系统
        bs.logout()
        
        # 自动删除生成的数据文件和图表文件
        try:
            # 获取用户确认
            delete_files = input("是否删除生成的数据文件和图表文件？(y/n): ").strip().lower()
            if delete_files == 'y':
                # 删除数据文件
                data_files = glob.glob(os.path.join(data_folder, '*.csv'))
                for file in data_files:
                    os.remove(file)
                    print(f'已删除数据文件: {file}')
                
                # 删除图表文件
                chart_files = glob.glob(os.path.join(chart_folder, '*.png'))
                for file in chart_files:
                    os.remove(file)
                    print(f'已删除图表文件: {file}')
                
                print("所有生成的文件已删除。")
            else:
                print("文件未删除，保留在相应文件夹中。")
        except Exception as e:
            print(f'删除文件时发生错误: {str(e)}')