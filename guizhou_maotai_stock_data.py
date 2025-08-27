import baostock as bs
import pandas as pd
import os
import baostock as bs

# 确保中文显示正常
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号

def get_maotai_stock_data():
    # 登录系统
    lg = bs.login()
    # 打印登录返回信息
    print(f'登录状态: {lg.error_code} {lg.error_msg}')
    
    # 获取贵州茅台(股票代码: 600519)的历史数据
    # 从2022年1月1日至今
    rs = bs.query_history_k_data_plus(
        "sh.600519",
        "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,isST",
        start_date='2020-01-01',
        end_date='',  # 空字符串表示取最近一个交易日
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
        
        # 保存数据到CSV文件
        csv_file = '贵州茅台_2020年至今_历史数据.csv'
        result.to_csv(csv_file, index=False, encoding='utf-8-sig')
        print(f'数据已保存到: {os.path.abspath(csv_file)}')
        
        # 简单的数据统计
        print('\n数据统计信息:')
        print(f'数据条数: {len(result)}')
        print(f'时间范围: {result["date"].min()} 至 {result["date"].max()}')
        print(f'收盘价统计:')
        print(result["close"].describe())
        
        # 绘制收盘价走势图
        plt.figure(figsize=(12, 6))
        plt.plot(result['date'], result['close'], 'r-', label='收盘价')
        plt.title('贵州茅台2015年至今收盘价走势')
        plt.xlabel('日期')
        plt.ylabel('收盘价(元)')
        plt.grid(True)
        plt.legend()
        
        # 为了避免x轴标签过密，只显示部分日期
        if len(result) > 60:
            plt.xticks(result['date'][::30])
        plt.tight_layout()
        
        # 保存图表
        plt.savefig('贵州茅台_2020年至今_收盘价走势图.png')
        print('走势图已保存到: 贵州茅台_2020年至今_收盘价走势图.png')
        
        # 显示图表
        plt.show()
        
        return result
    else:
        print('未获取到数据')
        return None
    
# 主函数
if __name__ == '__main__':
    try:
        # 调用函数获取数据
        df = get_maotai_stock_data()
    except Exception as e:
        print(f'发生错误: {str(e)}')
    finally:
        # 登出系统
        bs.logout()