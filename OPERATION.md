# 操作文档（基础版）

## 1. 本地验证

安装 Python 3.12、Git；在终端进入克隆后的项目目录。

```sh
git clone https://github.com/mqqqqy/Yao-Garbled-Circuit.git
cd Yao-Garbled-Circuit
python -m venv .venv
```

Linux: `source .venv/bin/activate`；Windows PowerShell: `.venv\Scripts\Activate.ps1`。
安装依赖并运行：

```sh
python -m pip install -r requirements.txt
python yao_gc.py --alice 25 --bob 30 --bits 8
python yao_gc.py --alice 30 --bob 25 --bits 8
python -m unittest -v
python benchmark.py --bits 8 16 32 64 --repeats 3 --out results/recheck
```

前两次比较预期 result 分别为 0 和 1。注意这只是模拟数据，父进程知道两个数值。

## 2. 华为云 ECS 部署（未执行）

先请老师确认 ECS 通用服务器是否满足“基于华为平台/产品/框架”的要求。
使用本人有权限的 ECS Linux 实例，建议 2 核 2–4GB，Python 3.12；
如果新建实例，先检查区域、收费方式和学校配额，不必开放对外应用端口。
使用云控制台的远程登录或 SSH（按控制台安全组要求限制来源）。
登录后执行以下命令（Ubuntu/Debian 环境，系统有 python3.12 时）：

```sh
sudo apt update
sudo apt install -y git python3 python3-venv
git clone https://github.com/mqqqqy/Yao-Garbled-Circuit.git
cd Yao-Garbled-Circuit
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python yao_gc.py --alice 25 --bob 30 --bits 8
python benchmark.py --bits 8 16 32 64 --repeats 10 --out results/huawei_ecs
```

如果系统 Python 版本不兼容，请使用发行版支持的 Python 3.12 环境，不要覆盖系统 Python。
保存 ECS 规格与运行截图（不要公开账号、密钥和公网 IP）、提交 SHA、环境 JSON、
测试日志及 CSV 文件；将实际云端结果与本地数据分开归档。测试结束后按实际计费规则停止或释放不再需要的资源。
如果仓库改为私有，需使用本人授权的 Git 方法（切勿将凭证写入仓库）。

## 3. 约两分钟视频录制安排

- 00–20 秒：显示 ECS 实例及终端，介绍任务与环境，遮挡账号和地址。
- 20–50 秒：进入仓库，展示两个不同模拟比较输入及结果。
- 50–80 秒：运行单元测试，查看通过记录。
- 80–110 秒：查看真实 ECS 性能实验汇总，解释随位宽增长的门数、OT 数及开销。
- 110–120 秒：介绍半诚实模型、安全边界和项目结论。
视频必须在实际云端实验后录制，不能将本地输出冒充云端。
