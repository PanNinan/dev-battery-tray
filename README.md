# 外设电量托盘 (dev-battery-tray)

在 Windows 系统托盘实时显示 2.4G 无线键盘/鼠标电量的轻量工具。专为 Windows 原生读不到电量的廉价 2.4G 接收器(Telink/OnMicro 方案)设计——这类设备不走标准 HID 电池通道,Windows 设置里永远不会显示它们的电量。

托盘图标直接显示电量数字:绿(>40)/ 黄(20~40)/ 红(<20)/ 灰(未知),悬停可看全部设备。

## 功能特性

- 托盘图标显示所有设备的**最低电量**,悬停查看明细,右键菜单立即刷新
- 30 秒自动轮询;设备睡眠时保留最后一次有效读数
- **自动发现**:轮询时监听厂商心跳帧,发现新设备自动加入托盘并记录到日志
- 开机自启(菜单里一键开关)、单文件主程序,零后台服务
- 纯 Python 实现,无需编译,无需管理员权限

## 已验证设备

| 设备 | 接收器 USB VID:PID | 芯片/方案 | 验证结果 |
|---|---|---|---|
| A4Tech 2.4G 键盘 | `09DA:0025` | HS6209 (OnMicro) | ✅ 电量正常 |
| 通用 2.4G 鼠标 | `1EA7:0064` ("2.4G Mouse") | Telink 系 | ✅ 电量正常 |
| Fantech Raigor 等通用 2.4G 鼠标 | `1EA7:0066` | 同族协议 | 理论兼容,未实测 |

你的接收器是否适用?插上后运行 [tools/probe_battery.py](tools/probe_battery.py) 一键验证。协议细节见 [docs/PROTOCOL.md](docs/PROTOCOL.md)。

## 安装与运行

需要 Windows 10/11 + Python 3.10+:

```powershell
cd dev-battery-tray
python -m venv .venv
.venv\Scripts\python -m pip install hidapi pystray pillow
.venv\Scripts\pythonw -I battery_tray.pyw      # 或者双击 start_tray.bat
```

- 图标默认收在任务栏右下角 `^`(隐藏图标)里;想固定显示:设置 → 个性化 → 任务栏 → 其他系统托盘图标 → 打开对应开关
- 退出:托盘图标右键 → 退出
- 重新启动:双击 `start_tray.bat`

## 工作原理(简版)

向接收器的厂商 HID 集合(`FFB5:0001`)写入查询报表 `[B5 05 00 00 00 00 00 00]`,接收器流式返回 256 字节状态页,其中 chunk `0x94` 就是 `[id, state, 电量%, extra]`。完整字段说明、心跳帧格式和已知怪癖见 [docs/PROTOCOL.md](docs/PROTOCOL.md)。

## 常见问题

- **数字一直不变?** 设备睡眠/关机后停止上报,接收器缓存最后数值。唤醒设备(动一动/按按键)后最多 30 秒更新。
- **拔掉接收器还显示电量?** 不会。接收器拔出后 30 秒内(点"立即刷新"则立刻)该项显示 `—`。注意:接收器**插着**但设备关机/睡眠时仍显示缓存值,这是固件行为,无法区分。
- **能和 Wireless-Device-Battery-Monitor 一起用吗?** 不要。两个程序同时查询同一接收器会互相抢应答帧,导致读数不稳定。
- **新设备怎么接入?** 工具自动记录未知设备心跳到 `unknown_devices.log`;把日志内容发到 issue,即可把该设备正式支持。
- **刷新频率能改吗?** 改 `battery_tray.pyw` 里的 `POLL_SECONDS = 30`。不建议低于 10 秒。

## 项目结构

```
dev-battery-tray/
├── battery_tray.pyw      # 主程序(托盘 + 轮询)
├── start_tray.bat        # 手动启动入口
├── docs/
│   ├── PROTOCOL.md       # 2.4G 接收器电量协议全文
│   └── DEVELOPMENT.md    # 开发过程记录、排障笔记、方法论
└── tools/                # 探测/验证脚本(排查与扩展设备支持用)
    ├── probe_battery.py  # 一键验证你的接收器是否适用
    └── ...
```

## 致谢

协议逆向来源:[krisgfx9/Wireless-Device-Battery-Monitor](https://github.com/krisgfx9/Wireless-Device-Battery-Monitor) 的 raigor 驱动及其引用的 [tuttizpro218/t20-battery](https://github.com/tuttizpro218/t20-battery)。

## 许可证

[MIT](LICENSE)

