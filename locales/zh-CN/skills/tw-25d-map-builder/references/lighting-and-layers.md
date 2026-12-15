# 一天中的光照、建筑浮起和室内

## 先确认工具

首选 [Gemini Nano Banana 3](https://aistudio.google.com/docs/models/gemini-nano-banana-3)。只将当前会话确实可用且能完成这一步的型号传给 `--available`。缺少入口时省略参数，交接母图、遮罩和[提示词](prompts.md)。用户明确指定 GPT 试画时才加 `--gpt-trial`，可用时另传 `--available gpt-image`。命令只返回离线计划，不探测客户端、不联网、不出图。真实调用另看授权和额度。Gemini 原图直接保留，GPT 轻度去噪见[技能入口](../SKILL.md)。

将 `<skill-root>`、`<work>` 替换为本技能目录、项目测试目录。所有输出用新路径。规划和比例检查只用 Python 标准库。对齐与拆层需要 NumPy 和带 SIFT 的 OpenCV，白底抠图还需 Pillow。未经授权不安装。

```sh
python -B "<skill-root>/scripts/plan_map_art.py" --available gemini-nano-banana-3
```

## 先锁定地面，再做全天差分

1. 写实与二次元手绘分别固定白天原图。先画按米计量的地块与路网。用近似正俯视的平行投影，沿南北方向俯拍，镜头从水平向下约 70° 起试。按占地面积定房屋大小。核对上、中、下三区同向等长的参照线，不能把近处的一排画得更大。室内用 90° 正俯视。
2. `survey.json` 填 `canvas` 像素宽高、`worldMeters` 对应地面宽深、`elevationDegrees` 设计俯角（默认 90）、`tolerance` 相对误差及 `samples` 数组。每区两轴都要实际量取。单项形如 `{"id":"north","y":150,"widthPx":100,"widthMeters":10,"depthPx":94,"depthMeters":10}`。沿地面量，避开立面、斜框和留白。工具只核对输入数据，发现明显近大远小就退回母图。
3. 在同一白天母图上分别编辑黄昏、亮灯夜景、熄灯月夜。文件名依次为 `day.png`、`dusk.png`、`night.png`、`moon.png`。准备同尺寸 8 位 RGB 原图。门槛、桥墩、屋檐、台阶锁位。对齐只能修小偏移，结构变动要重画。检查 `registration.json` 和各处锚点，避免重影。无需超分。

```sh
python -B "<skill-root>/scripts/check_map_scale.py" --input "<work>/survey.json" --report "<work>/scale.json"
python -B "<skill-root>/scripts/register_map_frames.py" --day "<work>/day.png" --frame "dusk=<work>/dusk.png" --frame "night=<work>/night.png" --frame "moon=<work>/moon.png" --out "<work>/frames"
```

4. 用 [时钟](../templates/tw_map_lighting.mjs) 与[合成器](../templates/tw_map_frames.mjs)按 24 个整点设置逐分钟插值，跨午夜回绕。四张关键光照图合成全天，交付时说明哪些是原画、哪些是插值。样例另保留 17 时 30 分的纯黄昏。需要独立手绘的某小时就单独交付。街灯、窗灯和营业表分开。可控电灯只放在亮灯层，避免停电后仍亮。

## 分开处理原位和浮起

- 在 `outlines.json` 填 `canvas` 像素宽高和 `buildings` 数组。每项含 `id`、可见边界 `outline`（母图像素顶点对）、可选的镂空环 `holes`、`lightingProfile`、`backup` 和 `occluded`。原位只沿实际可见部分描边，避开树、邻楼和投影。原位蒙版不可重叠。
- 在相同画布上只移除目标建筑及归属投影，补上庭院、路面与地基，保留前景。四张清底图放在 `clean` 下，用相同文件名。省略 `--plates` 时只会做邻近像素修补，可用于试排。遮挡重绘需要专门的完整建筑图。
- 给被遮挡者标 `occluded: true`。裁框向外留约两成余量。使用能够编辑遮罩或拆层的入口，提示“只保留这栋建筑，补全被树和邻楼挡住的墙脚、檐角和台阶，保持已见像素、原机位与落地点，不带地面、投影或周围物件，背景透明”。优先完整透明图。白底格子图才需第二条命令，检查白墙、浅瓦和格边。各时段统一裁框和透明通道，按屋脊和接地线回贴，记录裁图左上角在母图中的 `x,y`。

```sh
python -B "<skill-root>/scripts/extract_map_buildings.py" --frames "<work>/frames" --outlines "<work>/outlines.json" --plates "<work>/clean" --out "<work>/layers"
python -B "<skill-root>/scripts/key_map_sprites.py" --input "<work>/sheet.png" --cols 2 --rows 1 --ids bell cafe --out "<work>/redrawn"
```

- 第一条命令产出 `buildings.json`、原位图集、分时段补底图集和分栋图片。原位按可见像素点击，悬停按完整透明通道发光，选中时在原位补底，建筑最后绘制并加落影。浮起后点击跟随新轮廓。空白点击清除选中。缺少标记建筑的完整图会报错。检查遮挡、边缘、光照与复位后再进室内。

## 逐栋、逐层、逐种室内用途制作

每种室内用途各备同名的四张图，共用室外时钟。每层锁定楼梯口、门、窗、承重墙和房间坐标。房间路径在本层画布内，彼此不重叠。开关按房间、楼层、整栋、营业表依次查找。断电时仅 `backup: true` 能用电。`windowless: true` 房间全天使用室内灯亮灭两图，避免地下室漏进日光。日间也要独立开关的电灯另设灯光层。

### 接入示例

以下是宿主绘制函数内的片段。用 `bundle` 加载建筑清单，`mask` 为原位图集。`patches`、`outdoorFrames`、`bellFrames`、`floorFrames` 分别为四个已解码的图像集合，键均为 `day/dusk/night/moon`。`scene` 是原尺寸地图画布上下文，`display` 和 `indoor` 分别负责屏幕与本层。`deskPath` 是房间的 Path2D。`rect`、`point`、`lift` 使用同一局部 CSS 像素坐标，`dpr` 为屏幕像素比。`visible` 按探索状态过滤建筑。示例中的位置和编号按项目替换。

```js
import { lightingAt } from './tw_map_lighting.mjs';
import { TWBuildingLayers } from './tw_map_buildings.mjs';
import { paintFloorHour } from './tw_map_interiors.mjs';

const restored = new Map([['bell', { x: 148, y: 42, frames: bellFrames }]]);
const layers = new TWBuildingLayers(bundle, mask, patches, { restored });
const grid = false;
const time = lightingAt(21 * 60 + 15, { grid });
const overrides = new Map([['bell', false], ['bell/1F/desk', true]]);
layers.expose(scene, outdoorFrames, time, { grid, overrides });
function pick(point) {
  layers.select(layers.hit(point, rect, { lift, visible }));
  redraw();
}
function paintBuildings() {
  layers.draw(display, scene.canvas, rect, { lift, visible, dpr });
}
paintFloorHour(indoor, floorFrames, time, {
  grid, overrides, building: { id: 'bell' }, floor: { id: '1F' },
  rooms: [{ id: 'desk', path: deskPath, backup: true }]
});
```

时间、图像或供电变更后重新调用 `expose`。指针移动时用 `hit` 更新 `layers.hover`。在 `redraw` 里先画地图，调用 `paintBuildings`，再画黑雾、路线和头像。点击调用 `pick`，触控无需悬停。离开时解绑监听，调用 `layers.destroy()`。点选只作用于界面。移动和存档仍按[探索约定](exploration.md)走。
