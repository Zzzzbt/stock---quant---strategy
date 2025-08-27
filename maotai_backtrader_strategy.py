import backtrader as bt
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import os

# 确保中文显示正常
plt.rcParams['font.sans-serif'] = ['SimHei']  # 用来正常显示中文标签
plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号

# 策略1: 简单移动平均线交叉策略
class MaotaiSMAStrategy(bt.Strategy):
    params = (
        ('sma_fast_period', 5),  # 短期移动平均线周期
        ('sma_slow_period', 20),  # 长期移动平均线周期
        ('printlog', False),  # 是否打印日志
    )

    def log(self, txt, dt=None, doprint=False):
        ''' 日志函数，用于记录策略的运行状态 '''
        if self.params.printlog or doprint:
            dt = dt or self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} {txt}')

    def __init__(self):
        # 引用数据的收盘价
        self.dataclose = self.datas[0].close
        
        # 跟踪订单状态
        self.order = None
        self.buyprice = None
        self.buycomm = None
        
        # 添加移动平均线指标
        self.sma_fast = bt.indicators.SimpleMovingAverage(
            self.datas[0], period=self.params.sma_fast_period)
        self.sma_slow = bt.indicators.SimpleMovingAverage(
            self.datas[0], period=self.params.sma_slow_period)
        
        # 交叉信号指标
        self.crossover = bt.indicators.CrossOver(self.sma_fast, self.sma_slow)

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            # 订单已提交或接受，不做处理
            return

        # 检查订单是否完成
        if order.status in [order.Completed]:
            if order.isbuy():  # 买入订单完成
                self.log(f'买入执行，价格: {order.executed.price:.2f}, 成本: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:  # 卖出订单完成
                self.log(f'卖出执行，价格: {order.executed.price:.2f}, 收入: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
            
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单取消/保证金不足/被拒绝')

        # 完成后重置订单
        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易利润，总: {trade.pnl:.2f}, 净: {trade.pnlcomm:.2f}')

    def next(self):
        # 记录收盘价
        self.log(f'收盘价: {self.dataclose[0]:.2f}')

        # 检查是否有未完成的订单
        if self.order:
            return

        # 简单的移动平均线交叉策略
        # 如果没有持仓，且短期均线上穿长期均线，则买入
        if not self.position:
            if self.crossover > 0:
                self.log('买入信号: 短期均线上穿长期均线')
                # 买入下单，使用全部可用资金的95%
                self.order = self.buy(size=None)
        # 如果持有仓位，且短期均线下穿长期均线，则卖出
        else:
            if self.crossover < 0:
                self.log('卖出信号: 短期均线下穿长期均线')
                # 卖出全部持仓
                self.order = self.sell(size=self.position.size)

    def stop(self):
        self.log(f'(SMA快速={self.params.sma_fast_period}, SMA慢速={self.params.sma_slow_period}) 最终资产价值: {self.broker.getvalue():.2f}', doprint=True)

# 策略2: MACD策略
class MaotaiMACDStrategy(bt.Strategy):
    params = (
        ('macd1', 12),  # 快线周期
        ('macd2', 26),  # 慢线周期
        ('macdsig', 9),  # 信号线周期
        ('printlog', False),  # 是否打印日志
    )

    def log(self, txt, dt=None, doprint=False):
        if self.params.printlog or doprint:
            dt = dt or self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None
        
        # 添加MACD指标
        self.macd = bt.indicators.MACD(
            self.datas[0], 
            period_me1=self.params.macd1,
            period_me2=self.params.macd2,
            period_signal=self.params.macdsig
        )
        self.macd_crossover = bt.indicators.CrossOver(self.macd.macd, self.macd.signal)

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(f'买入执行，价格: {order.executed.price:.2f}, 成本: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:
                self.log(f'卖出执行，价格: {order.executed.price:.2f}, 收入: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
            
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单取消/保证金不足/被拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易利润，总: {trade.pnl:.2f}, 净: {trade.pnlcomm:.2f}')

    def next(self):
        self.log(f'收盘价: {self.dataclose[0]:.2f}')

        if self.order:
            return

        # MACD策略：当MACD线上穿信号线时买入，下穿时卖出
        if not self.position:
            if self.macd_crossover > 0:
                self.log('买入信号: MACD线上穿信号线')
                self.order = self.buy(size=None)
        else:
            if self.macd_crossover < 0:
                self.log('卖出信号: MACD线下穿信号线')
                self.order = self.sell(size=self.position.size)

    def stop(self):
        self.log(f'(MACD {self.params.macd1}, {self.params.macd2}, {self.params.macdsig}) 最终资产价值: {self.broker.getvalue():.2f}', doprint=True)

# 策略3: RSI策略
class MaotaiRSIStrategy(bt.Strategy):
    params = (
        ('rsi_period', 14),  # RSI周期
        ('rsi_low', 30),  # RSI超卖阈值
        ('rsi_high', 70),  # RSI超买阈值
        ('printlog', False),  # 是否打印日志
    )

    def log(self, txt, dt=None, doprint=False):
        if self.params.printlog or doprint:
            dt = dt or self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None
        
        # 添加RSI指标
        self.rsi = bt.indicators.RSI(
            self.datas[0], 
            period=self.params.rsi_period
        )

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(f'买入执行，价格: {order.executed.price:.2f}, 成本: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:
                self.log(f'卖出执行，价格: {order.executed.price:.2f}, 收入: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
            
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单取消/保证金不足/被拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易利润，总: {trade.pnl:.2f}, 净: {trade.pnlcomm:.2f}')

    def next(self):
        self.log(f'收盘价: {self.dataclose[0]:.2f}, RSI: {self.rsi[0]:.2f}')

        if self.order:
            return

        # RSI策略：RSI低于超卖阈值时买入，高于超买阈值时卖出
        if not self.position:
            if self.rsi[0] < self.params.rsi_low:
                self.log(f'买入信号: RSI({self.rsi[0]:.2f}) 低于超卖阈值({self.params.rsi_low})')
                self.order = self.buy(size=None)
        else:
            if self.rsi[0] > self.params.rsi_high:
                self.log(f'卖出信号: RSI({self.rsi[0]:.2f}) 高于超买阈值({self.params.rsi_high})')
                self.order = self.sell(size=self.position.size)

    def stop(self):
        self.log(f'(RSI周期={self.params.rsi_period}, 超卖={self.params.rsi_low}, 超买={self.params.rsi_high}) 最终资产价值: {self.broker.getvalue():.2f}', doprint=True)

# 策略4: 布林带策略
class MaotaiBollingerStrategy(bt.Strategy):
    params = (
        ('period', 20),  # 布林带周期
        ('devfactor', 2.0),  # 标准差倍数
        ('printlog', False),  # 是否打印日志
    )

    def log(self, txt, dt=None, doprint=False):
        if self.params.printlog or doprint:
            dt = dt or self.datas[0].datetime.date(0)
            print(f'{dt.isoformat()} {txt}')

    def __init__(self):
        self.dataclose = self.datas[0].close
        self.order = None
        self.buyprice = None
        self.buycomm = None
        
        # 添加布林带指标
        self.bollinger = bt.indicators.BollingerBands(
            self.datas[0], 
            period=self.params.period,
            devfactor=self.params.devfactor
        )

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(f'买入执行，价格: {order.executed.price:.2f}, 成本: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
                self.buyprice = order.executed.price
                self.buycomm = order.executed.comm
            else:
                self.log(f'卖出执行，价格: {order.executed.price:.2f}, 收入: {order.executed.value:.2f}, 佣金: {order.executed.comm:.2f}')
            
            self.bar_executed = len(self)

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log('订单取消/保证金不足/被拒绝')

        self.order = None

    def notify_trade(self, trade):
        if not trade.isclosed:
            return

        self.log(f'交易利润，总: {trade.pnl:.2f}, 净: {trade.pnlcomm:.2f}')

    def next(self):
        self.log(f'收盘价: {self.dataclose[0]:.2f}, 上轨: {self.bollinger.top[0]:.2f}, 中轨: {self.bollinger.mid[0]:.2f}, 下轨: {self.bollinger.bot[0]:.2f}')

        if self.order:
            return

        # 布林带策略：价格跌破下轨时买入，涨破上轨时卖出
        if not self.position:
            if self.dataclose[0] < self.bollinger.bot[0]:
                self.log('买入信号: 价格跌破布林带下轨')
                self.order = self.buy(size=None)
        else:
            if self.dataclose[0] > self.bollinger.top[0]:
                self.log('卖出信号: 价格涨破布林带上轨')
                self.order = self.sell(size=self.position.size)

    def stop(self):
        self.log(f'(布林带周期={self.params.period}, 标准差倍数={self.params.devfactor}) 最终资产价值: {self.broker.getvalue():.2f}', doprint=True)

# 加载数据函数
def load_stock_data(csv_file):
    # 读取CSV文件
    df = pd.read_csv(csv_file)
    
    # 将日期列转换为datetime类型并设置为索引
    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)
    
    # 转换为Backtrader所需的数据格式
    data = bt.feeds.PandasData(
        dataname=df,
        fromdate=df.index.min(),
        todate=df.index.max(),
        open='open',
        high='high',
        low='low',
        close='close',
        volume='volume',
        openinterest=None
    )
    
    return data

# 回测函数
def run_backtest(data, strategy_class, params=None, initial_cash=100000.0, commission=0.001):
    # 创建回测引擎
    cerebro = bt.Cerebro()
    
    # 添加数据
    cerebro.adddata(data)
    
    # 添加策略
    if params:
        cerebro.addstrategy(strategy_class, **params)
    else:
        cerebro.addstrategy(strategy_class)
    
    # 设置初始资金
    cerebro.broker.setcash(initial_cash)
    
    # 设置佣金比例
    cerebro.broker.setcommission(commission=commission)
    
    # 添加分析器
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trade_analyzer')
    
    # 打印初始资金
    print(f'初始资金: {initial_cash:.2f}')
    
    # 运行回测
    results = cerebro.run()
    
    # 获取策略实例
    strategy = results[0]
    
    # 打印最终资金
    final_value = cerebro.broker.getvalue()
    print(f'最终资金: {final_value:.2f}')
    print(f'收益率: {(final_value - initial_cash) / initial_cash * 100:.2f}%')
    
    # 打印分析结果
    print('\n业绩指标分析:')
    try:
        sharpe = strategy.analyzers.sharpe.get_analysis()
        print(f'Sharpe比率: {sharpe["sharperatio"]:.2f}' if 'sharperatio' in sharpe else 'Sharpe比率: 无法计算')
    except:
        print('Sharpe比率: 无法计算')
        
    try:
        drawdown = strategy.analyzers.drawdown.get_analysis()
        print(f'最大回撤: {drawdown["max"]["drawdown"]:.2f}%')
    except:
        print('最大回撤: 无法计算')
        
    try:
        returns = strategy.analyzers.returns.get_analysis()
        print(f'总回报率: {returns["rnorm100"]:.2f}%')
    except:
        print('总回报率: 无法计算')
    
    # 交易统计
    try:
        trade_analysis = strategy.analyzers.trade_analyzer.get_analysis()
        print('\n交易统计:')
        print(f'总交易次数: {trade_analysis["total"]["closed"]}')
        if trade_analysis.get('won'):
            print(f'盈利交易次数: {trade_analysis["won"]["total"]}')
        if trade_analysis.get('lost'):
            print(f'亏损交易次数: {trade_analysis["lost"]["total"]}')
    except:
        print('交易统计: 无法获取')
    
    # 绘制结果
    cerebro.plot(style='candlestick')
    
    return results, cerebro

# 参数优化函数
def optimize_strategy(data, strategy_class, params_ranges):
    # 创建回测引擎
    cerebro = bt.Cerebro()
    
    # 添加数据
    cerebro.adddata(data)
    
    # 添加优化策略
    cerebro.optstrategy(strategy_class, **params_ranges)
    
    # 设置初始资金
    cerebro.broker.setcash(100000.0)
    
    # 设置佣金比例
    cerebro.broker.setcommission(commission=0.001)
    
    # 运行优化
    print('\n开始参数优化...')
    results = cerebro.run(maxcpus=1)
    
    return results

# 策略比较函数
def compare_strategies(data):
    results_dict = {}  # 创建一个字典来存储每个策略的结果
    strategies = [
        ('简单移动平均线交叉策略', MaotaiSMAStrategy),  # SMA策略
        ('MACD策略', MaotaiMACDStrategy),  # MACD策略
        ('RSI策略', MaotaiRSIStrategy),  # RSI策略
        ('布林带策略', MaotaiBollingerStrategy)  # 布林带策略
    ]
    
    print('\n=== 开始多策略比较 ===')
    print('=' * 60)  # 打印分隔线
    
    # 依次运行每个策略并生成详细图表
    for name, strategy_class in strategies:
        print(f'\n运行 {name} ...')
        
        # 创建回测引擎
        cerebro = bt.Cerebro()
        cerebro.adddata(data)  # 添加数据
        cerebro.addstrategy(strategy_class)  # 添加策略
        cerebro.broker.setcash(100000.0)  # 设置初始资金
        cerebro.broker.setcommission(commission=0.001)  # 设置佣金比例
        
        # 添加分析器以评估策略表现
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')  # 夏普比率分析器
        cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')  # 最大回撤分析器
        cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')  # 收益率分析器
        cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trade_analyzer')  # 交易分析器
        
        # 运行回测
        results = cerebro.run()
        strategy = results[0]  # 获取策略实例
        
        # 收集结果数据
        final_value = cerebro.broker.getvalue()  # 最终资金
        returns = (final_value - 100000.0) / 100000.0 * 100  # 计算收益率
        
        # 提取分析指标
        try:
            sharpe = strategy.analyzers.sharpe.get_analysis().get('sharperatio', None)
        except:
            sharpe = None  # 如果无法计算Sharpe比率，设为None
        
        try:
            max_drawdown = strategy.analyzers.drawdown.get_analysis().get('max', {}).get('drawdown', None)
        except:
            max_drawdown = None  # 如果无法计算最大回撤，设为None
        
        try:
            total_trades = strategy.analyzers.trade_analyzer.get_analysis().get('total', {}).get('closed', 0)
            won_trades = strategy.analyzers.trade_analyzer.get_analysis().get('won', {}).get('total', 0)
            win_rate = (won_trades / total_trades * 100) if total_trades > 0 else 0  # 计算胜率
        except:
            total_trades = 0
            win_rate = 0
        
        # 存储结果
        results_dict[name] = {
            'final_value': final_value,
            'returns': returns,
            'sharpe': sharpe,
            'max_drawdown': max_drawdown,
            'total_trades': total_trades,
            'win_rate': win_rate
        }
        
        print(f'{name}: 最终资金={final_value:.2f}, 收益率={returns:.2f}%')  # 打印当前策略的结果
        
        # 为每个策略生成详细可视化图表并保存
        chart_filename = f'{name}_详细回测图.png'
        fig = cerebro.plot(style='candlestick', iplot=False)[0][0]  # 获取图表对象
        fig.savefig(chart_filename)
        print(f'{name} 详细回测图表已保存到: {chart_filename}')
        plt.close(fig)  # 关闭图表以释放内存
    
    print('\n' + '=' * 60)
    print('\n=== 策略比较结果汇总 ===')
    print('-' * 80)  # 打印分隔线
    print(f'{"策略名称":<20} | {"最终资金":>10} | {"收益率(%)":>10} | {"Sharpe比率":>10} | {"最大回撤(%)":>12} | {"交易次数":>8} | {"胜率(%)":>8}')
    print('-' * 80)  # 打印分隔线
    
    for name, metrics in results_dict.items():
        # 处理可能的None值，确保格式化正确
        sharpe_str = f'{metrics["sharpe"]:.2f}' if metrics["sharpe"] is not None else 'N/A'
        max_drawdown_str = f'{metrics["max_drawdown"]:.2f}' if metrics["max_drawdown"] is not None else 'N/A'
        
        print(f'{name:<20} | {metrics["final_value"]:>10.2f} | {metrics["returns"]:>10.2f} | ' + \
              f'{sharpe_str:>10} | {max_drawdown_str:>12} | ' + \
              f'{metrics["total_trades"]:>8} | {metrics["win_rate"]:>8.2f}')
    
    print('-' * 80)  # 打印分隔线
    
    # 绘制策略比较图表
    plot_strategy_comparison(results_dict)

# 绘制策略比较图表
def plot_strategy_comparison(results_dict):
    strategies = list(results_dict.keys())
    returns = [metrics['returns'] for metrics in results_dict.values()]
    max_drawdown = [metrics['max_drawdown'] if metrics['max_drawdown'] is not None else 0 for metrics in results_dict.values()]
    sharpe = [metrics['sharpe'] if metrics['sharpe'] is not None else 0 for metrics in results_dict.values()]
    
    # 创建图表
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 15))
    
    # 收益率柱状图
    ax1.bar(strategies, returns, color='skyblue')
    ax1.set_title('各策略收益率比较')
    ax1.set_ylabel('收益率 (%)')
    ax1.grid(True, linestyle='--', alpha=0.7)
    
    # 最大回撤柱状图
    ax2.bar(strategies, max_drawdown, color='lightcoral')
    ax2.set_title('各策略最大回撤比较')
    ax2.set_ylabel('最大回撤 (%)')
    ax2.grid(True, linestyle='--', alpha=0.7)
    
    # Sharpe比率柱状图
    ax3.bar(strategies, sharpe, color='lightgreen')
    ax3.set_title('各策略Sharpe比率比较')
    ax3.set_ylabel('Sharpe比率')
    ax3.grid(True, linestyle='--', alpha=0.7)
    
    # 设置布局
    plt.tight_layout()
    plt.savefig('策略比较结果.png')
    print('策略比较图表已保存到: 策略比较结果.png')
    plt.show()

# 主函数
def main():
    # 数据文件路径
    csv_file = '贵州茅台_2020年至今_历史数据.csv'
    
    # 检查文件是否存在
    if not os.path.exists(csv_file):
        print(f'数据文件 {csv_file} 不存在，请先运行 guizhou_maotai_stock_data.py 生成数据')
        return
    
    # 加载数据
    data = load_stock_data(csv_file)
    
    # 默认执行所有四个策略的比较
    print('默认执行所有四个策略的回测和比较...')
    compare_strategies(data)

if __name__ == '__main__':
    main()