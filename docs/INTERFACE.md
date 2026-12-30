# OptoLint 签核接口

`lint.normalize.normalize_project(project)` 返回规则共用的标准工程对象。输入可以是工程字典，也可以直接是元件数组。空工程得到 `{"components": [], "nets": [], "params": {}}`。转换保留原有顺序和工程附加字段，不修改输入。对标准工程再次调用，结果相同。

`lint.runner.run_lint(project)` 在分发规则前调用适配器。CLI 的 `load_project` 已完成转换，所以可直接调用 `run_normalized`，让规则、SVG 和修正建议共用坐标。规则可实现 `check(project)` 或 `check(components, nets, params)`，按只读方式使用输入。形参名 `spec` 和 `parameters` 也会收到标准 `params`。报告参数表由 `run_lint` 的 `parameters` 实参单独提供。

## 标准工程示例

下例只展示两个元件的连接。对它运行全部八条规则时，恒流检测电阻规则会报告 `CS_RESISTOR_NOT_FOUND`。

```json
{
  "components": [
    {"refdes": "U1", "model": "TIA", "attrs": {}, "pins": {"IN-": "TIA_IN"}, "x": 0, "y": 0},
    {"refdes": "D1", "model": "photodiode", "attrs": {}, "pins": {"K": "TIA_IN"}, "x": 2, "y": 0}
  ],
  "nets": [
    {
      "name": "TIA_IN",
      "pins": [{"refdes": "U1", "pin": "IN-"}, {"refdes": "D1", "pin": "K"}],
      "segments": [{"points": [[0, 0], [2, 0]]}],
      "length_mm": 2,
      "guard_ring": true
    }
  ],
  "params": {"coord_unit": "mm", "max_hiz_trace_mm": 5, "pd_refdes": ["D1"]}
}
```

## 单位和来源

所有规则使用 **毫米**。输入的原始坐标按以下优先级换算一次。

1. `params.coord_unit` 优先。支持 `mm`、`mil`、`inch`，忽略大小写。直接传工程时也接受 `in`。1 mil = 0.0254 mm，1 inch = 25.4 mm。未知单位触发 `ValueError`。
2. 合并解析器输出时，使用 `assumptions.unit_scale_mm` 给出的每个原始单位对应的毫米数。`parser/net_geom.py` 默认假设 PCB 坐标为 mil。目录模式指定单位时，计算几何长度也用该比例。
3. 其余输入默认 mm，包括单独传入的 `load_components` 结果。未声明单位的空参数保持 `{}`。指定单位或换算后，`params.coord_unit` 为 `mm`。

换算范围包括元件、网络引脚、`power_pins` 的 `x/y`、走线点和光窗矩形（含宽高）。`x_mm/y_mm` 按轴优先。已有 `*_mm` 数值、间距表和封装尺寸始终按毫米读取。缺失坐标不补零。解析器的 `assumptions`、`pin_nets`、`copper_regions` 等源数据保留原口径，规则从标准字段读取。

## components

标准值为对象数组。也接受以位号为键的元件字典。数组不排序，字典按插入顺序展开。

| 字段 | 标准值和兼容输入 |
|---|---|
| `refdes` | 位号字符串。依次取 `refdes`、`ref`、`designator`、解析器识别的 `attrs` 位号字段、字典键。未知为 `null` |
| `model` | 型号。缺失时沿用解析器的 `MODEL_KEYS` 顺序从 `attrs` 取字符串，再回退到 `partId`，未知为 `null` |
| `attrs` | 属性对象，默认 `{}`。保留 `Value`、`Vf`、`If_max`、`Power`、`Package` 等原值。顶层 `value`、`resistance_ohm`、`rated_power_w`、`power_w`、`vf_v`、`if_max_a` 补入缺失属性，`value_ohm` 可补 `resistance_ohm` |
| `pins` | 脚名或脚号字符串到网名字符串的映射，默认 `{}`。也接受 `[{"name":"IN-","net":"TIA_IN"}]`，脚名也可写作 `pin`。保留 `IN-`、`IN+`、`OUT`，不从脚号猜功能 |
| 可选字段 | `x/y` 为毫米数或 `null`。`width_mm/height_mm` 及旧名 `width/height` 为毫米。保留 `id`、`source_file`、`role`、`kind`、`type`、`side`、`domain`、`voltage_v` 等 |

## nets

标准值为网络对象数组。输入可用 `{"N":["U1.2","D1.K"]}`、`{"N":{"pins":[...]}}` 或 `{"N":2.5}`，最后一种表示走线长度 2.5 mm。

| 字段 | 标准值和兼容输入 |
|---|---|
| `name` | 网名字符串。映射取键，数组项按 `name`、`net`、`netName` 取值。无名项跳过 |
| `pins` | 引脚对象数组，默认 `[]`。成员来源按 `pins`、`nodes`、`connections`、`refdes`、`components`、`members` 取首个非空值 |
| 引脚对象 | `refdes` 和 `pin` 为字符串，缺脚号用 `""`，可附带 `x/y`。接受 `"U1"`、`"U1.2"`、`"U1-2"`、二元组、二元素数组和对象。对象可用 `component_id` 关联元件 `id`，无法确定所属位号时跳过 |
| `segments` | 走线对象数组，默认 `[]`。每项用 `points` 表示至少两个 `[x,y]` 点。支持 `traces`、`start/end` 或 `x1/y1/x2/y2`。保留层号和来源文件 |
| `length_mm` | 可选数值，按 `length_mm`、`trace_length_mm`、`routed_length_mm`、`length` 取首个数值，均为毫米。显式 0 有效。保留解析器的 `trace_length_mm`，目录中的 NET 声明优先于几何估算 |
| 其他属性 | 保留保护环 `guard_ring`、铺铜 `pour`、挖空 `keepout` 及规则已支持的别名，保留 `side`、`voltage_v` 等。eprj3 目录加载时，POUR/POURED/FILL 铜皮按同名网回填 `pour=true`（只标已存在的网，POLY 板框不算）；异名网铺铜与高阻节点的几何重叠未判，挖空由 params `pour_keepout_nets` 签核。PD 识别不认功耗缩写 `Pd - Power Dissipation` 与 USB PD，真 PD 靠 photodiode/光电二极管/BPW 系或裸 `PD` 认 |

适配器按网名、位号、脚号补齐平铺的 `pin_nets` 和元件侧连接。先保留已有网络，再追加新出现的网络。网络只列位号时，可从元件侧原位补入脚号。元件侧显式引脚映射优先，否则取首次出现的连接。若功率网和采样网共享同一脚，网络侧保留两条记录。

## params

标准值为对象。工程按 `params`、`spec`、字典形式的 `parameters` 读取。外部参数文件先经过 [params_guard](../lint/params_guard.py) 校验，显式 `--params` 优先于目录内的 `params.json`。直接传给 runner 的扩展字段保留。别名只补缺失的标准键，规则继续决定默认值、阈值和判定。

数值后缀 `_v`、`_a`、`_w`、`_ohm` 分别表示 V、A、W、Ω。比例以 0 到 1 的小数表示。元件属性里的 `20mA`、`4.7kΩ` 等原始字符串交由原规则解析。参数文件用数值，例如 20 mA 写成 `0.02`。

| 规则 | 参数与输入约定 |
|---|---|
| LED 串电流 | `supply_voltage_v`（`vcc_v`、`vsupply_v`）、`led_vf_v`（`vf_v`、`vf`）、`led_if_max_a`（`if_max_a`、`if_max`）、`resistor_power_w`（`resistor_rated_power_w`、`rated_power_w`）、`derating_factor` |
| 恒流检测电阻 | `cs_refdes`（`sense_refdes`，规则优先读 `refdes`）、`target_current_a`（`i_target_a`、`iled_a`）、`sense_voltage_v`（`vref_v`、`vcs_v`）、`expected_resistance_ohm`。直接传参还支持 `tolerance_frac`、`derating_frac` |
| TIA 极性 | `max_hiz_trace_mm` |
| 保护环 | `high_z_nets`、`guard_ring_nets`、`pour_keepout_nets` 为网名数组 |
| PD 与运放间距 | `pd_refdes`、`opamp_refdes` 为位号数组，`max_pd_opamp_dist_mm` 或 `max_dist_mm` 为距离上限 |
| 退耦 | `decouple_caps` 为位号数组，`power_nets` 为网名数组，`power_pins` 为含 `refdes,x,y` 及可选 `net` 的对象数组。上限用 `max_dist_mm` |
| 高低压间距 | `hv_refdes`、`lv_refdes` 为位号数组。`hv_threshold_v`、`voltage_v`、`isolation_voltage_v`、`min_clearance_mm`。表 `clearance_table_mm` 接受电压到间距的映射或 `[[V,mm],...]` |
| 光窗 | `keepout` 为含 `x_min,y_min,x_max,y_max` 的矩形数组，兼容单矩形及 `x,y,w,h`，依次兼容 `keepouts`、`optical_window`、`keepout_rect`。`keepout_exempt` 为位号数组 |

表中位号数组和网名数组均可输入单个字符串。外部参数文件中的 `pd_refdes`、`opamp_refdes` 按现有校验器要求填写单个字符串，适配器再包成数组。

## warning

规则通常返回告警数组，无告警返回 `[]`。runner 也接受单个对象或字符串。`normalize_warning(raw, rule)` 仅保留 [report.json](../schemas/report.json) 的 `warnings` 项允许的字段。

```json
{"level":"warning","code":"NO_GUARD_RING","message":"高阻节点未见保护环","refdes":"U1","net":"TIA_IN","position":{"x_mm":0,"y_mm":0,"layer":"top"}}
```

- 必填 `level` 为 `info`、`warning`、`error`，兼容 `severity`，无效时用 `warning`。
- 必填 `code` 匹配 `^[A-Z][A-Z0-9_]{2,31}$`。缺失时用大写规则名，格式错误时用 `RULE_WARNING`。
- 必填 `message` 为 1 至 2000 个字符，兼容 `msg` 和纯字符串，空值回退到规则名加“告警”。
- 可选 `refdes` 匹配 `^[A-Za-z]{1,4}[0-9]{1,5}$`，`net` 为 1 至 128 个字符。可选 `position` 须同时有 `x_mm/y_mm`，均为 −1000 至 1000 mm 的有限数值。可选 `layer` 为 `top`、`bottom` 或 `inner`。超长文本截断，无效可选字段省略。
- `suggestion` 或 `action` 由 runner 单独收进 `suggestions`。单条规则加载或执行失败时记录 `RULE_CRASH`，继续运行其余规则。
