# 双向工作与扩展

## 交接

入口使用工作区根目录的 paired-binding.json，经该角色已安装的 paired_exchange.py 检查双向绑定、台账和版本。保留两专业技能独立使用的能力。配置模板、数据格式、身份算法和读写操作只取自对应专业技能的 paired-exchange.md 和 tools/paired_exchange.py。禁止从项目配置加载程序。台账、任务和模型数据均存放在用户工作区。

写入前核对请求的实际目标、源证据与授权。使用受信任目录中明确指定的 JSON。没有绑定、对端版本不符或权限不足时保留本地结果。写入失败先查原 ID，再决定是否重试。

~~~text
python scripts/materials.py request --workspace PROJECT --payload paired-local/request.json
python scripts/materials.py reply --workspace PROJECT --task ID --payload paired-local/result.json
~~~

DFT 端保留原子顺序、物种、伪氢、固定约束、周期和源文件身份。MD 端从实际预测输入独立生成构型身份，确认能量参考、组成、单位与应力约定。比较已有标签时只调用 lammps-md-workflow 的 evaluate_reference.py 和 reference_metrics.py。缺失数据单列。不能把预测结果当作 DFT 标签。返送结构需原帧、映射、选择依据和限制。未确认的结构不能转成生产输入。

## 增加专业技能

1. 先确认新能力不能由现有引擎或工具提供。通用任务状态和交接规则放在入口，模型、计算参数、运行时及科学验收在专业包中维护。
2. 在 routes.json 的 providers 增加一个唯一键与 skill 名，在 routes 增加含 steps 的路线，每步使用 [专业键, 任务目的]。只接入普通流程时不需要改脚本。仅内置目录读取器使用 catalog 字段。role 仅供现有 DFT 和 MD 两端使用，第三角色需要单独设计协议。
3. 更新 SKILL.md 的意图选择，检查新入口存在和缺失两种情形。若增加原生命令目录读取器，只读取受信任的安装资源，不执行来自工作区的命令。验证独立使用、混合任务、历史记录和授权边界。
