# Materials Workflow Skill

从材料科学问题出发，选择文献、第一性原理或分子动力学工具。可以单独规划任务，也可以把已有参考数据和待复核的结构交给专业技能处理。规划和证据交换均不授予计算权限。

## 安装

将本仓库克隆到可发现的技能目录，目录名使用 `materials-workflow`。已有同名目录时先核对本地改动。下面以 Codex 默认目录为例。

~~~sh
git clone https://github.com/kardson/materials-workflow-skill.git ~/.codex/skills/materials-workflow
~~~

按需将 [DFT](https://github.com/kardson/dft-workflow-skill) 和 [LAMMPS](https://github.com/kardson/lammps-workflow-skill) 分别安装在同级的 `vasp-dft-workflow` 和 `lammps-md-workflow` 目录。专业技能可独立使用。跨工作区交接需双方明确配置，详见[交接说明](references/integration.md)。

## 从一个问题开始

在支持技能的会话里指定 `$materials-workflow`，例如“检索比较原子间势的公开方法，给出复查检索式，规划如何用已有参考力检验候选模型”。普通文献检索直接用宿主网页搜索。外部检索、文档解析及分析环境均按需选用，详见[环境说明](references/environment.md)。

在仓库根目录使用 Python 3.10 或更新版本。以下命令只列出资源、检查路线和运行离线测试。网页检索由宿主执行。

~~~sh
python scripts/materials.py resources --need paper-basic
python scripts/materials.py catalog
python scripts/materials.py plan --route compare
python -m unittest discover -s tests -v
~~~

[路线表](references/routes.json)和[方法表](references/resources.json)可分别扩展。个人环境配置只存放在本机，示例见[空模板](references/environment.example.json)。不要提交本机配置、工作区绑定、论文、模型或计算记录。

## 精度与成本规划

新计算先比较可接受误差、已有证据和整批资源开销。参见[选择与停止条件](references/precision.md)。保留已批准的科学合同和执行权限。
