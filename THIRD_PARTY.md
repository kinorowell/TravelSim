# 第三方依赖与地图服务

核心前端使用 Vue 3、Leaflet、Lucide。构建和测试使用 TypeScript、Vite、vue-tsc 和 Playwright。后端使用 CPython、FastAPI、Pydantic、Uvicorn、websockets 和 qrcode。Windows 使用 PyInstaller。版本以 package-lock.json 和 requirements.txt 为准。随附 NOTICES.txt 汇总本次构建环境中主要运行库及打包依赖的许可原文。再分发请保留原作者版权和许可，更新依赖后重新检查。PyInstaller 的许可含引导程序分发例外。

在线底图 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。遵守[标准瓦片政策](https://operations.osmfoundation.org/policies/tiles/)，仅用于交互浏览，禁止批量下载。离线示意图由本项目手绘生成，分发包不含第三方瓦片。可选高德服务遵循[高德开放平台](https://lbs.amap.com/)的使用条款与配额，参考[路径规划](https://lbs.amap.com/api/webservice/guide/api/newroute)和[搜索服务](https://lbs.amap.com/api/webservice/guide/api/search)。自行添加底图前需确认使用、显示、缓存、导出及署名权限，尤其注意高德返回内容的展示限制。不要将第三方路线数据、授权码或真实用户信息加入示例或分发包。

TravelSim 自身尚未选择开源许可证。公开发布前请由权利人确定授权方式。

