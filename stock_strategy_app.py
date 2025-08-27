import gradio as gr
# 首先设置matplotlib后端，确保在导入backtrader前设置
import matplotlib
matplotlib.use('Agg', force=True)
import matplotlib.pyplot as plt

# 然后再导入其他库
import backtrader as bt
import pandas as pd
import baostock as bs
import os
import glob
from datetime import datetime, timedelta

# 设置matplotlib中文字体
plt.rcParams["font.family"] = ["SimHei", "WenQuanYi Micro Hei", "Heiti TC"]
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# 全局变量：跟踪上一次回测生成的文件
previous_files = []

# 清理上一次回测生成的文件
def clean_previous_files():
    """清理上一次回测生成的文件"""
    global previous_files
    if previous_files:
        print("开始清理上一次回测生成的文件...")
        for file_path in previous_files:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    print(f"已删除文件: {file_path}")
            except Exception as e:
                print(f"删除文件 {file_path} 时出错: {str(e)}")
        # 清空列表
        previous_files = []
        print("清理完成")

# 定义数据文件夹和图表文件夹
current_dir = os.path.dirname(os.path.abspath(__file__))
data_folder = os.path.join(current_dir, 'data_folder')
chart_folder = os.path.join(current_dir, 'chart_folder')

# 确保文件夹存在
os.makedirs(data_folder, exist_ok=True)
os.makedirs(chart_folder, exist_ok=True)

# SMA交叉策略
class SMAStrategy(bt.Strategy):
    params = (
        ('fast_period', 5),
        ('slow_period', 20),
    )

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f'{dt.isoformat()}, {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None

        # 添加移动平均线指标
        self.fast_sma = bt.indicators.SimpleMovingAverage(
            self.datas[0], period=self.p.fast_period)
        self.slow_sma = bt.indicators.SimpleMovingAverage(
            self.datas[0], period=self.p.slow_period)
        
        # 交叉信号
        self.crossover = bt.indicators.CrossOver(self.fast_sma, self.slow_sma)

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():  # 买入执行
                self.log(f'买入: 价格={order.executed.price:.2f}, 成本={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:  # 卖出执行
                self.log(f'卖出: 价格={order.executed.price:.2f}, 收入={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单 取消/保证金不足/拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易结果: 毛利润={trade.pnl:.2f}, 净利润={trade.pnlcomm:.2f}')

    def next(self):
        if self.order:
            return

        # 检查是否在市场中
        if not self.position:
            # 快速均线上穿慢速均线，买入信号
            if self.crossover > 0:
                self.log(f'买入信号: 收盘价={self.dataclose[0]:.2f}')
                self.order = self.buy()
        else:
            # 快速均线下穿慢速均线，卖出信号
            if self.crossover < 0:
                self.log(f'卖出信号: 收盘价={self.dataclose[0]:.2f}')
                self.order = self.sell()

    def stop(self):
        self.log(f'(快速均线周期={self.p.fast_period}, 慢速均线周期={self.p.slow_period}) - 最终价值={self.broker.getvalue():.2f}')

# MACD策略
class MACDStrategy(bt.Strategy):
    params = (
        ('fast_period', 12),
        ('slow_period', 26),
        ('signal_period', 9),
    )

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f'{dt.isoformat()}, {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None

        # 添加MACD指标
        self.macd = bt.indicators.MACD(
            self.datas[0],
            period_me1=self.p.fast_period,
            period_me2=self.p.slow_period,
            period_signal=self.p.signal_period
        )

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():  # 买入执行
                self.log(f'买入: 价格={order.executed.price:.2f}, 成本={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:  # 卖出执行
                self.log(f'卖出: 价格={order.executed.price:.2f}, 收入={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单 取消/保证金不足/拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易结果: 毛利润={trade.pnl:.2f}, 净利润={trade.pnlcomm:.2f}')

    def next(self):
        if self.order:
            return

        # 检查是否在市场中
        if not self.position:
            # MACD线上穿信号线，买入信号
            if self.macd.macd[0] > self.macd.signal[0] and self.macd.macd[-1] <= self.macd.signal[-1]:
                self.log(f'买入信号: 收盘价={self.dataclose[0]:.2f}')
                self.order = self.buy()
        else:
            # MACD线下穿信号线，卖出信号
            if self.macd.macd[0] < self.macd.signal[0] and self.macd.macd[-1] >= self.macd.signal[-1]:
                self.log(f'卖出信号: 收盘价={self.dataclose[0]:.2f}')
                self.order = self.sell()

    def stop(self):
        self.log(f'(MACD参数: 快线={self.p.fast_period}, 慢线={self.p.slow_period}, 信号线={self.p.signal_period}) - 最终价值={self.broker.getvalue():.2f}')

# RSI策略
class RSIStrategy(bt.Strategy):
    params = (
        ('rsi_period', 14),
        ('oversold', 30),
        ('overbought', 70),
    )

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f'{dt.isoformat()}, {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None

        # 添加RSI指标
        self.rsi = bt.indicators.RSI(
            self.datas[0],
            period=self.p.rsi_period
        )

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():  # 买入执行
                self.log(f'买入: 价格={order.executed.price:.2f}, 成本={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:  # 卖出执行
                self.log(f'卖出: 价格={order.executed.price:.2f}, 收入={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单 取消/保证金不足/拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易结果: 毛利润={trade.pnl:.2f}, 净利润={trade.pnlcomm:.2f}')

    def next(self):
        if self.order:
            return

        # 检查是否在市场中
        if not self.position:
            # RSI低于超卖线，买入信号
            if self.rsi[0] < self.p.oversold and self.rsi[-1] >= self.p.oversold:
                self.log(f'买入信号: 收盘价={self.dataclose[0]:.2f}, RSI={self.rsi[0]:.2f}')
                self.order = self.buy()
        else:
            # RSI高于超买线，卖出信号
            if self.rsi[0] > self.p.overbought and self.rsi[-1] <= self.p.overbought:
                self.log(f'卖出信号: 收盘价={self.dataclose[0]:.2f}, RSI={self.rsi[0]:.2f}')
                self.order = self.sell()

    def stop(self):
        self.log(f'(RSI参数: 周期={self.p.rsi_period}, 超卖={self.p.oversold}, 超买={self.p.overbought}) - 最终价值={self.broker.getvalue():.2f}')

# 布林带策略
class BollingerStrategy(bt.Strategy):
    params = (
        ('period', 20),
        ('devfactor', 2.0),
    )

    def log(self, txt, dt=None):
        dt = dt or self.datas[0].datetime.date(0)
        print(f'{dt.isoformat()}, {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None

        # 添加布林带指标
        self.bband = bt.indicators.BollingerBands(
            self.datas[0],
            period=self.p.period,
            devfactor=self.p.devfactor
        )

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():  # 买入执行
                self.log(f'买入: 价格={order.executed.price:.2f}, 成本={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:  # 卖出执行
                self.log(f'卖出: 价格={order.executed.price:.2f}, 收入={order.executed.value:.2f}, 佣金={order.executed.comm:.2f}')
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单 取消/保证金不足/拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易结果: 毛利润={trade.pnl:.2f}, 净利润={trade.pnlcomm:.2f}')

    def next(self):
        if self.order:
            return

        # 检查是否在市场中
        if not self.position:
            # 价格跌破下轨，买入信号
            if self.dataclose[0] < self.bband.bot[0] and self.dataclose[-1] >= self.bband.bot[-1]:
                self.log(f'买入信号: 收盘价={self.dataclose[0]:.2f}, 下轨={self.bband.bot[0]:.2f}')
                self.order = self.buy()
        else:
            # 价格突破上轨，卖出信号
            if self.dataclose[0] > self.bband.top[0] and self.dataclose[-1] <= self.bband.top[-1]:
                self.log(f'卖出信号: 收盘价={self.dataclose[0]:.2f}, 上轨={self.bband.top[0]:.2f}')
                self.order = self.sell()

    def stop(self):
        self.log(f'(布林带参数: 周期={self.p.period}, 标准差倍数={self.p.devfactor}) - 最终价值={self.broker.getvalue():.2f}')

# 获取股票名称
def get_stock_name(stock_code):
    try:
        lg = bs.login()
        if lg.error_code != '0':
            print(f'登录失败: {lg.error_msg}')
            return stock_code
        
        # 查询股票名称
        rs = bs.query_stock_basic(code=stock_code)
        data_list = []
        while (rs.error_code == '0') & rs.next():
            data_list.append(rs.get_row_data())
        
        if data_list:
            stock_name = data_list[0][1]
            return f'{stock_name}_{stock_code}'
        else:
            return stock_code
    except Exception as e:
        print(f'获取股票名称时出错: {str(e)}')
        return stock_code
    finally:
        bs.logout()

# 获取股票数据
def get_stock_data(stock_code, start_date, end_date=None):
    try:
        # 如果未指定结束日期，则使用今天
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # 登录baostock
        lg = bs.login()
        if lg.error_code != '0':
            print(f'登录失败: {lg.error_msg}')
            return None, None, stock_code
        
        # 查询股票历史K线数据
        rs = bs.query_history_k_data_plus(stock_code, 
                                          "date,code,open,high,low,close,volume,amount,adjustflag",
                                          start_date=start_date,
                                          end_date=end_date,
                                          frequency="d", 
                                          adjustflag="3")
        
        if rs.error_code != '0':
            print(f'获取数据失败: {rs.error_msg}')
            return None, None, stock_code
        
        # 处理数据
        data_list = []
        while (rs.error_code == '0') & rs.next():
            data_list.append(rs.get_row_data())
        
        if not data_list:
            print('未获取到数据')
            return None, None, stock_code
        
        # 转换为DataFrame
        df = pd.DataFrame(data_list, columns=rs.fields)
        
        # 转换数据类型
        numeric_columns = ['open', 'high', 'low', 'close', 'volume', 'amount']
        for col in numeric_columns:
            df[col] = pd.to_numeric(df[col])
        
        # 转换日期格式
        df['date'] = pd.to_datetime(df['date'])
        
        # 生成CSV文件名称
        stock_name = get_stock_name(stock_code)
        csv_filename = f'{stock_name}_{start_date}_{end_date}.csv'
        csv_file = os.path.join(data_folder, csv_filename)
        
        # 保存为CSV文件
        df.to_csv(csv_file, index=False, encoding='utf-8')
        print(f'股票数据已保存到: {csv_file}')
        # 添加到previous_files列表
        global previous_files
        previous_files.append(csv_file)
        
        # 绘制并保存收盘价走势图
        plt.figure(figsize=(12, 6))
        plt.plot(df['date'], df['close'], label='收盘价')
        plt.title(f'{stock_name} 收盘价走势 ({start_date} 至 {end_date})')
        plt.xlabel('日期')
        plt.ylabel('价格')
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        
        # 保存图表
        chart_filename = os.path.join(chart_folder, f'{stock_name}_收盘价走势图.png')
        plt.savefig(chart_filename)
        print(f'收盘价走势图已保存到: {chart_filename}')
        plt.close()
        # 添加到previous_files列表
        previous_files.append(chart_filename)
        
        return df, csv_file, stock_name
    except Exception as e:
        print(f'获取股票数据时出错: {str(e)}')
        return None, None, stock_code
    finally:
        bs.logout()

# 加载股票数据到Backtrader格式
def load_stock_data(csv_file):
    # 创建数据馈送
    data = bt.feeds.GenericCSVData(
        dataname=csv_file,
        datetime=0,  # 日期列索引
        open=2,      # 开盘价列索引
        high=3,      # 最高价列索引
        low=4,       # 最低价列索引
        close=5,     # 收盘价列索引
        volume=6,    # 成交量列索引
        dtformat='%Y-%m-%d',  # 日期格式
        timeframe=bt.TimeFrame.Days,  # 时间周期
        compression=1,  # 压缩
        fromdate=datetime.strptime(pd.read_csv(csv_file).iloc[0]['date'], '%Y-%m-%d'),
        todate=datetime.strptime(pd.read_csv(csv_file).iloc[-1]['date'], '%Y-%m-%d')
    )
    return data

# 运行回测
def run_backtest(data, strategy_class, strategy_name):
    try:
        # 创建回测引擎
        cerebro = bt.Cerebro()
        
        # 添加数据
        cerebro.adddata(data)
        
        # 添加策略
        cerebro.addstrategy(strategy_class)
        
        # 设置初始资金
        initial_cash = 100000.0
        cerebro.broker.setcash(initial_cash)
        
        # 设置佣金
        cerebro.broker.setcommission(commission=0.001)  # 佣金为0.1%
        
        # 添加分析器
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
        cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
        cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trade_analyzer')
        
        # 运行回测
        print(f'初始资金: {initial_cash:.2f}')
        results = cerebro.run()
        strategy = results[0]
        final_value = cerebro.broker.getvalue()
        print(f'最终资金: {final_value:.2f}')
        
        # 计算收益率
        returns = (final_value - initial_cash) / initial_cash * 100
        print(f'收益率: {returns:.2f}%')
        
        # 获取分析结果
        sharpe = strategy.analyzers.sharpe.get_analysis().get('sharperatio', None)
        max_drawdown = strategy.analyzers.drawdown.get_analysis().get('max', {}).get('drawdown', None)
        
        # 计算交易次数和胜率
        try:
            total_trades = strategy.analyzers.trade_analyzer.get_analysis().get('total', {}).get('closed', 0)
            won_trades = strategy.analyzers.trade_analyzer.get_analysis().get('won', {}).get('total', 0)
            win_rate = (won_trades / total_trades * 100) if total_trades > 0 else 0  # 计算胜率
        except:
            total_trades = 0
            win_rate = 0
        
        # 存储结果
        results_dict = {
            'final_value': final_value,
            'returns': returns,
            'sharpe': sharpe,
            'max_drawdown': max_drawdown,
            'total_trades': total_trades,
            'win_rate': win_rate
        }
        
        # 为策略生成详细可视化图表并保存
        chart_filename = os.path.join(chart_folder, f'{strategy_name}_详细回测图.png')
        
        # 确保使用Agg后端，防止弹出图表窗口
        import matplotlib
        original_backend = matplotlib.get_backend()
        matplotlib.use('Agg', force=True)
        
        # 绘制图表但不显示
        fig = cerebro.plot(style='candlestick', iplot=False, plotdist=0)[0][0]  # 获取图表对象
        fig.savefig(chart_filename)
        print(f'详细回测图表已保存到: {chart_filename}')
        plt.close(fig)  # 关闭图表以释放内存
        
        # 恢复原始后端
        matplotlib.use(original_backend, force=True)
        
        # 添加到previous_files列表
        global previous_files
        previous_files.append(chart_filename)
        
        # 生成性能指标表格
        metrics_table = f"""<table border='1' cellspacing='0' cellpadding='5'>
            <tr><th>指标</th><th>值</th></tr>
            <tr><td>最终资金</td><td>{final_value:.2f}</td></tr>
            <tr><td>收益率</td><td>{returns:.2f}%</td></tr>
            <tr><td>Sharpe比率</td><td>{sharpe:.2f}</td></tr>
            <tr><td>最大回撤</td><td>{max_drawdown:.2f}%</td></tr>
            <tr><td>交易次数</td><td>{total_trades}</td></tr>
            <tr><td>胜率</td><td>{win_rate:.2f}%</td></tr>
        </table>"""
        
        return results_dict, metrics_table, chart_filename
    except Exception as e:
        print(f'回测过程中出错: {str(e)}')
        return None, f"回测过程中出错: {str(e)}", None

# 比较多个策略
def compare_strategies(data, stock_name):
    try:
        results_dict = {}
        strategy_charts = []
        
        # 定义要比较的策略
        strategies = {
            'SMA交叉策略': SMAStrategy,
            'MACD策略': MACDStrategy,
            'RSI策略': RSIStrategy,
            '布林带策略': BollingerStrategy
        }
        
        # 运行每个策略
        for name, strategy_class in strategies.items():
            print(f'\n正在运行{name}...')
            results, _, chart_file = run_backtest(data, strategy_class, f'{stock_name}_{name}')
            if results:
                results_dict[name] = results
                if chart_file:
                    strategy_charts.append(chart_file)
        
        # 绘制策略比较图表
        comparison_chart = plot_strategy_comparison(results_dict, stock_name)
        
        # 生成比较结果表格
        comparison_table = generate_comparison_table(results_dict)
        
        return results_dict, comparison_table, strategy_charts, comparison_chart
    except Exception as e:
        print(f'比较策略时出错: {str(e)}')
        return None, f"比较策略时出错: {str(e)}", None, None

# 绘制策略比较图表
def plot_strategy_comparison(results_dict, stock_name):
    try:
        strategies = list(results_dict.keys())
        returns = [metrics['returns'] for metrics in results_dict.values()]
        max_drawdown = [metrics['max_drawdown'] if metrics['max_drawdown'] is not None else 0 for metrics in results_dict.values()]
        sharpe = [metrics['sharpe'] if metrics['sharpe'] is not None else 0 for metrics in results_dict.values()]
        
        # 创建图表
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 15))
        
        # 收益率柱状图
        ax1.bar(strategies, returns, color='skyblue')
        ax1.set_title(f'{stock_name}各策略收益率比较')
        ax1.set_ylabel('收益率 (%)')
        ax1.grid(True, linestyle='--', alpha=0.7)
        
        # 最大回撤柱状图
        ax2.bar(strategies, max_drawdown, color='lightcoral')
        ax2.set_title(f'{stock_name}各策略最大回撤比较')
        ax2.set_ylabel('最大回撤 (%)')
        ax2.grid(True, linestyle='--', alpha=0.7)
        
        # Sharpe比率柱状图
        ax3.bar(strategies, sharpe, color='lightgreen')
        ax3.set_title(f'{stock_name}各策略Sharpe比率比较')
        ax3.set_ylabel('Sharpe比率')
        ax3.grid(True, linestyle='--', alpha=0.7)
        
        plt.tight_layout()
        
        # 保存图表
        chart_filename = os.path.join(chart_folder, f'{stock_name}_策略比较结果.png')
        plt.savefig(chart_filename)
        print(f'策略比较图表已保存到: {chart_filename}')
        plt.close(fig)
        # 添加到previous_files列表
        global previous_files
        previous_files.append(chart_filename)
        
        return chart_filename
    except Exception as e:
        print(f'绘制策略比较图表时出错: {str(e)}')
        return None

# 生成比较结果表格
def generate_comparison_table(results_dict):
    try:
        table = """<table border='1' cellspacing='0' cellpadding='5'>
            <tr>
                <th>策略名称</th>
                <th>最终资金</th>
                <th>收益率(%)</th>
                <th>Sharpe比率</th>
                <th>最大回撤(%)</th>
                <th>交易次数</th>
                <th>胜率(%)</th>
            </tr>"""
        
        for name, metrics in results_dict.items():
            # 处理可能的None值
            sharpe_str = f'{metrics["sharpe"]:.2f}' if metrics["sharpe"] is not None else 'N/A'
            max_drawdown_str = f'{metrics["max_drawdown"]:.2f}' if metrics["max_drawdown"] is not None else 'N/A'
            
            table += f"""
            <tr>
                <td>{name}</td>
                <td>{metrics["final_value"]:.2f}</td>
                <td>{metrics["returns"]:.2f}</td>
                <td>{sharpe_str}</td>
                <td>{max_drawdown_str}</td>
                <td>{metrics["total_trades"]}</td>
                <td>{metrics["win_rate"]:.2f}</td>
            </tr>"""
        
        table += "</table>"
        return table
    except Exception as e:
        print(f'生成比较表格时出错: {str(e)}')
        return f"生成比较表格时出错: {str(e)}"

# Gradio应用主函数
def backtest_app(stock_code, start_date, end_date, strategy_choice):
    try:
        # 清理上一次回测生成的文件
        clean_previous_files()
        # 显示加载状态
        status_message = "正在获取股票数据..."
        
        # 获取股票数据
        df, csv_file, stock_name = get_stock_data(stock_code, start_date, end_date)
        
        if df is None or csv_file is None:
            return "", f"获取股票数据失败，请检查股票代码和日期范围。", None, None, None
        
        status_message = "正在加载数据进行回测..."
        
        # 加载数据到Backtrader格式
        data = load_stock_data(csv_file)
        
        # 根据选择运行相应的策略
        if strategy_choice == "简单移动平均线交叉策略":
            status_message = "正在运行简单移动平均线交叉策略..."
            results, metrics_table, chart_file = run_backtest(data, SMAStrategy, f'{stock_name}_简单移动平均线交叉策略')
            if results:
                # 单一策略时：显示main_chart，不显示strategy_gallery
                return status_message, metrics_table, chart_file, None, None
            else:
                return status_message, "回测失败", None, None, None
        elif strategy_choice == "MACD策略":
            status_message = "正在运行MACD策略..."
            results, metrics_table, chart_file = run_backtest(data, MACDStrategy, f'{stock_name}_MACD策略')
            if results:
                # 单一策略时：显示main_chart，不显示strategy_gallery
                return status_message, metrics_table, chart_file, None, None
            else:
                return status_message, "回测失败", None, None, None
        elif strategy_choice == "RSI策略":
            status_message = "正在运行RSI策略..."
            results, metrics_table, chart_file = run_backtest(data, RSIStrategy, f'{stock_name}_RSI策略')
            if results:
                # 单一策略时：显示main_chart，不显示strategy_gallery
                return status_message, metrics_table, chart_file, None, None
            else:
                return status_message, "回测失败", None, None, None
        elif strategy_choice == "布林带策略":
            status_message = "正在运行布林带策略..."
            results, metrics_table, chart_file = run_backtest(data, BollingerStrategy, f'{stock_name}_布林带策略')
            if results:
                # 单一策略时：显示main_chart，不显示strategy_gallery
                return status_message, metrics_table, chart_file, None, None
            else:
                return status_message, "回测失败", None, None, None
        elif strategy_choice == "比较所有策略":
            status_message = "正在比较所有策略..."
            results_dict, comparison_table, strategy_charts, comparison_chart = compare_strategies(data, stock_name)
            if results_dict:
                # 比较策略时：不显示main_chart，显示strategy_gallery和comparison_chart
                return status_message, comparison_table, None, comparison_chart, strategy_charts
            else:
                return status_message, "比较策略失败", None, None, None
        else:
            return status_message, "无效的策略选择", None, None, None
    except Exception as e:
        return "", f"应用程序发生错误: {str(e)}", None, None, []

# 创建Gradio界面
def create_gradio_interface():
    # 设置默认日期（过去一年到今天）
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
    
    with gr.Blocks(title="股票策略回测系统", theme=gr.themes.Soft()) as app:
        gr.Markdown("""
        # 股票策略回测系统
        输入股票代码和日期范围，选择回测策略，点击开始回测按钮查看结果。
        示例股票代码: sh.600519 (贵州茅台), sz.000858 (五粮液), sz.000001 (平安银行)
        """)
        
        with gr.Row():
            with gr.Column(scale=1):
                stock_code = gr.Textbox(label="股票代码", value="sh.600519", placeholder="请输入股票代码，如: sh.600519")
                start_date_input = gr.Textbox(label="开始日期", value=start_date, placeholder="YYYY-MM-DD")
                end_date_input = gr.Textbox(label="结束日期", value=end_date, placeholder="YYYY-MM-DD，留空表示至今")
                strategy_choice = gr.Dropdown(
                    label="选择回测策略",
                    choices=["简单移动平均线交叉策略", "MACD策略", "RSI策略", "布林带策略", "比较所有策略"],
                    value="简单移动平均线交叉策略"
                )
                start_button = gr.Button("开始回测", variant="primary")
                status_message = gr.Textbox(label="状态", interactive=False)
            
            with gr.Column(scale=2):
                metrics_table = gr.HTML(label="回测指标")
                with gr.Row():
                    main_chart = gr.Image(label="回测图表")
                    comparison_chart = gr.Image(label="策略比较图表")
                # 添加Gallery组件显示所有策略的详细回测图
                strategy_gallery = gr.Gallery(
                    label="所有策略详细回测图", 
                    show_label=True,
                    elem_id="gallery",
                    columns=[3], 
                    rows=[1], 
                    object_fit="contain", 
                    height="auto"
                )
        
        # 点击按钮触发回测
        start_button.click(
            fn=backtest_app,
            inputs=[stock_code, start_date_input, end_date_input, strategy_choice],
            outputs=[status_message, metrics_table, main_chart, comparison_chart, strategy_gallery]
        )
        
        gr.Markdown("""
        ### 说明
        - 数据来源: Baostock
        - 初始资金: 100,000 元
        - 佣金比例: 0.1%
        - 所有回测结果仅供参考，不构成投资建议
        """)
    
    return app

# 启动应用
if __name__ == '__main__':
    app = create_gradio_interface()
    # 配置为适应Render环境
    app.launch(server_name="0.0.0.0", server_port=7860)