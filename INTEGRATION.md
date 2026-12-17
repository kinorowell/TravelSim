# 开发者接入

## WebSocket 1.0

复制 public/sdk.js 到应用静态目录。运行时在 TravelSim「设备」页面取得实际地址与配对码。连接后 5 秒内发送一条 JSON 文本 {"code":"界面显示的码"}。十六进制码 120 秒有效，可配对多台设备。新码替代旧码，已连接会话保留。认证失败关闭码 4001，主动移除 4003。局域网端口仅提供 /ws、/sdk.js 和 /receiver.html，不提供模拟控制。

~~~js
import {TravelSim} from './sdk.js'
const client = new TravelSim('ws://127.0.0.1:8765/ws', prompt('配对码'))
const id = client.watchPosition(p => console.log(p.longitude, p.latitude, p.simulatedTime))
for (const event of ['connect','pause','resume','disconnect']) {
  client.addEventListener(event, () => console.log(event, client.getStatus()))
}
client.connect()
// 读取 client.getCurrentPosition()、client.getSimulatedTime()
// 销毁时 client.clearWatch(id) 和 client.disconnect()
~~~

Python 安装 requirements.txt 后运行 examples/client.py。浏览器测试可直接打开 /receiver.html。

每帧包含以下字段，实际数值随场景变化。

~~~json
{"version":"1.0","type":"location","sessionId":"demo","sequence":12,"isSimulated":true,
"coordinateSystem":"GCJ-02","longitude":104.0596,"latitude":30.6694,"speed":1.25,
"heading":100.9,"accuracy":5,"altitude":null,"movementMode":"步行",
"simulatedTime":"2026-12-16T11:30:00.000+08:00","sentAt":"2026-12-16T03:30:00+00:00",
"timeScale":10,"running":true,"done":false,"manual":false,"wait":0,
"distance":0,"remaining":668.09,"progress":0,"eta":"2026-12-16T11:39:24+08:00"}
~~~

sequence 为进程级递增序号，加载场景更换 sessionId。慢客户端允许跳帧。coordinateSystem 为 GCJ-02 或 WGS-84。speed 为 m/s，heading 从北顺时针度数，accuracy、altitude、distance、remaining 用米，wait 用虚拟秒，progress 为当前行程比例。手动时 remaining 与 eta 为空。eta 按当前速度及剩余停留估计。sentAt 使用真实 UTC；simulatedTime 使用带偏移的场景时间。暂停时持续发送相同业务时间。发送为真实 1–20 Hz，默认 5，不随倍率改变。WebSocket Ping/Pong 和 SDK 的 5 秒接收超时独立于模拟时钟。断开后读取位置和时间均为 null，异常关闭 1.5 秒后尝试重连，码过期需重新配对。

HTTPS 应用请在受控环境用具有设备信任证书的反向代理提供 wss，转发 /ws 的 Upgrade 和 Connection，限制来源及网络访问，禁止记录配对消息。或者由同机应用后端连接本地 ws 后通过已有 HTTPS 会话转发。手机的 127.0.0.1 指向手机自身。不要关闭浏览器安全策略。普通 ws 无加密，短码无法替代 TLS。

## 场景模型

examples/chengdu.json 是可执行样本。points 内 x 经度、y 纬度，wait 为到点停留秒数，name 可省略。crs 对整条路线生效。speed 为界面 km/h，scale 为时间倍率，start 必须有时区，repeat 取 once、loop 或 return。导入后先暂停。相同脚本在相同虚拟时刻可比较位置，真实网络帧时间会有差异。

## TravelAgent 适配建议

将 public/travel-agent.js 与 sdk.js 放在同一静态目录。适配器只接受 GCJ-02。以下接线函数由宿主实现。

~~~js
import {source} from './travel-agent.js'
const gps = source(geoPosition, (pos, badge, session) => {
  showSimulationBanner(badge, session)
  updateBlueDot(pos)
}, clearSimulatedState)
// 用户开启实验时 gps.simulate(url, code)
// 主动退出时 gps.stop()
~~~

1. 默认走 frontend/js/geo/geo.js 原定位。模拟时 geoEnsureFresh、geoRefresh、locateMe、餐厅检索中心和行程触发统一读取 gps.position()。为 null 时等待，不要回退到上个模拟点。停止真实监听或忽略异步旧回调。坐标直接传高德，禁止重复偏移。
2. pos.at 及定位新鲜度使用真实时间。frontend/sense-live.js 和 sense.js 的用餐窗口、冷却、到达时间与紧迫性判断统一使用 gps.now()，按实验时区解释日期。配对尚未完成时先检查位置。不要替换全局 Date 或改变网络超时。服务端判定也需显式注入实验时钟。
3. 实验请求携带不可变的模拟标志和 sessionId，在后端隔离临时存储，拒绝正式记忆、旅行记录和分析写入。gps.allowProductionWrite() 仅为前端门控，异步任务创建时即固定其归属。断开时取消请求、清除蓝点与冷却缓存、销毁实验会话、移除提示并重新获取真实定位。适配器在断开时主动退出，需显式重新启用。
4. 验证时分别测试真实模式、模拟午餐前后、冻结冷却、掉线和正式库零写入。这里未修改或实测宿主业务。

