# 黑雾、视野、头像和楼层

## 坐标与选点

读[港镇清单](../assets/examples/harbor.json)和[探索模块](../templates/tw_map_exploration.mjs)。示例是一张 420×980 米、9 列 21 行的长图，含 8 个公开地点、双向步行路径、三个独立楼层和两种画风的资源名。图片需按项目授权准备。清单中的地名和故事可以换。把它作为 `manifest.json`，将模块放在页面旁，示例放在本地模块脚本中。

- 原点在左上，横向向右，纵向向下。人物真实位置用 `mapId + spaceId + x + y`，两轴值都在 0 到 1 之间。米制坐标分别乘地图宽和高。20×15 米楼层的中心是 (10, 7.5) 米。网格从 A1 开始，12×12 的右下点落在 L12。网格名和四舍五入的小数仅供显示。
- 屏幕换算使用当前图片实际绘制矩形，包含留边、平移和缩放，单位是 CSS 像素。画布像素比只作用在渲染表面。反算落在图外时返回空。若不同画风有校正，投影和点选分别套正向与逆向校正，不要修改人物存档。点按、拖动、看路线、切图都不移动人物，不推进剧情，不开雾。
- 空间之间只通过门和楼梯连接。示例 `front` 把户外站点连接到一楼，`upper` 和 `lower` 是两个可以原路折返的连接。门槛和停靠点可以分开。进入后切换到该楼层坐标，回到室外恢复原站点与相机。换装修保持同层编号。不存在的美术资源必须能明确降级或阻断。地图、图层、头像都要能在横竖屏下重新定位。

```js
import { createExploration, createMapSpace, project, selectPoint, groupVisibleAvatars } from './tw_map_exploration.mjs';
const spec = window.__TW_MANIFEST__;
const runId = 'local-run-1';
const area = createExploration({ ...spec, runId });
const here = spec.locations.find(p => p.id === spec.start);
const player = { id:'p', kind:'player', name:'Lin', known:true, connected:true,
  x:here.x, y:here.y, spaceId:spec.spaceId, sightMeters:42 };
area.snapshot({ actors:[player], timelineMinutes:540, locations:spec.locations });
const rect = { left:12, top:-150, width:360, height:840 };
const screen = project(player, rect);
const selection = selectPoint(screen, rect);
const groups = groupVisibleAvatars(area.visibleActors());
const room = createMapSpace({ ...spec.rooms[0], mapId:spec.mapId });
const firstFloorCenter = room.normalize({ x:10, y:7.5 });
const link = spec.routes.find(r => r.from === here.id);
const target = spec.locations.find(p => p.id === link.to);
const steps = link.via.map(([x,y]) => ({x,y}));
function afterConfirmedMove() {
  area.travel(player.id, [here, ...steps, target], area.timeline() + link.minutes);
  return area.save();
}
```

示例没有自行调用 `afterConfirmedMove`。只有项目确认这一段移动后才调用一次，再让原有状态写入方保存新的角色位置和探索记录。下次操作从最新快照取起点，不要复用旧的 `here`。沙盒可以使用本地确认按钮，不能伪装成宿主回执。

## 看见、记住、获知

| 层 | 规则 |
|---|---|
| 黑雾 | `landPolygons` 是多个可探索多边形的并集。没给时用整个矩形。`fogMask()` 返回按栅格中心采样的透明度，未探索陆地为 255，水面和已探索处为 0。`fraction()` 只统计这部分陆地，精度受 `resolution` 影响。`fogAt()` 用原始岸线判定图内点，边缘与栅格可有半格差异。 |
| 视野 | 玩家以及已知且联络中的队友共享视野。近距 `sightMeters` 用世界米数计算，远距由 `farSightMeters` 指定或默认近距的三倍。远距仅揭地形。近处之外的已知普通人物不显示，未知人物即使站在身边也不显示。关掉黑雾只改变绘制。 |
| 发现 | 地点按 `discovered` 单独记忆。远距看见地形不等于听过某个地名。绘制使用 `locations()` 和 `visibleActors()`，不把原始人物表或未发现地点塞进隐藏标签、列表或提示。需要真正保密的信息应留在权威端。 |
| 移动 | `snapshot` 只处理当前位置，不推测两点之间走过的路。`travel` 只接受从当前观察者开始、由玩法确认的折线，沿途开雾。传送、换楼和跳时用快照。失联后停止共享新视野，已经传回的地形和路径保留。 |
| 轨迹 | 用剧情分钟裁剪最近 30 分钟，按路径长度分配各段时间。`visibleRoutes()` 展示已传回的历史。切换聊天、平行分支或读旧档必须恢复当时的存档。把现有时钟调早只会截断轨迹，无法倒推出哪些地形当时尚未探索。 |

## 头像与生命周期

先按视野过滤，再调用 `groupVisibleAvatars` 归并同空间内显示到同一小数位的头像。点开后仍能看到每位成员的原坐标。使用[界面模块](../templates/tw_map_lifecycle_and_bridge_template.mjs)的 `TWLeaderLineOverlay` 在屏幕空间安排头像和引线，避开工具栏、刘海和底部输入。拥挤时提供展开列表。人物落点保持不动。透明图层用 `TWPixelHitTester` 从最上层倒序查原始像素，透明处继续向下。平移、点击和捏合互斥，捏合松手后不得补发选点。

`TWMapLifecycleGuard` 管理需要重绘的帧、定时器、画布和清理。退出后移除自己注册的监听，撤销对象地址。对象存储或宿主适配须显式注入。不要假设父窗口存在，不要重复写角色状态。头像只代表一个人当前能被共享的位置，不能从头像显示状态反推剧情变化。

`save()` 返回 v1 探索记录，仅有探索、已发现地点、近期轨迹和剧情时间，不含人物权威数据。载入时核对地图、楼层、剧情分支 `runId`、几何和分辨率，再喂入人物快照。它不能直接读取其他作品的 v2 存档。接旧卡要先备份，在副本中明确转换单位、版本和角色编号，验证旧档读回、切换分支和退出重进。半径视野不计算墙体遮挡或寻路。如项目要求隔墙不可见，应由房间或可见域规则先过滤，楼层独立本身不能代替遮挡计算。
