# Yao-Garbled-Circuit

课程项目：基于华为云平台的 Yao 混淆电路安全比较协议设计与实现（基础版）。

## 范围和当前状态

实现无符号 n 位整数的安全比较 f(x,y)=[x>y]。Alice 为混淆方，Bob 为评估方。
采用第 5 章 2 选 1 不经意传输和第 6 章原始 Yao GC；不包含 P&P、Free-XOR、IKNP。
运行时使用两个独立 Python 子进程，通过 Pipe 交换 JSON 字节消息；
父进程为教学测试驱动，知道双方模拟输入。当前结果来自开发环境，**尚未实际部署至华为云**。

## 安装和使用

Python 3.12（已测试），Linux/Windows 可使用以下命令（Windows 用 PowerShell）：

```sh
python -m pip install -r requirements.txt
python yao_gc.py --alice 25 --bob 30 --bits 8
python -m unittest -v
python benchmark.py --bits 8 16 32 64 --repeats 3 --out results/local
```

输出 result=1 表示 Alice 大于 Bob，否则为 0（包含相等）。参数仅用于模拟，不要使用真实隐私数据。
`results/local/` 存放实际逐次记录、汇总、环境；复现实验会覆盖指定输出目录，建议换新目录。
各次密码学随机数使用 secrets；seed 仅固定模拟输入。

## 算法

1. 将比较转换为从最低位起的布尔电路：初始 c=0；d=a XOR b；
   c'=(a AND d) OR ((d XOR 1) AND c)。每位 5 个二输入门，最终输出 x>y。
2. Alice 为每根导线生成两个独立随机 128 位标签，使用 SHA-256 派生门表密钥；
   四行输出标签分别经 AES-GCM 加密，再随机打乱。Bob 试解密直至认证通过，
   不使用 Point-and-Permute 或 Free-XOR。
3. Alice 直接发送自身输入对应标签（不公开标签与比特映射）及常数标签；
   Bob 每个输入位运行一次基于 DH 的 2 选 1 OT，只取得所选输入标签。
   OT 采用 A=g^a、B=g^b A^c，Alice 计算 B^a 与 (B/A)^a，
   Bob 计算 A^b；使用带会话、索引和分支域分离的 SHA-256 KDF 及 AES-GCM。
4. Bob 按拓扑顺序评估，每个门只保留得到的标签，最后发送输出标签；
   Alice 解码并将比较结果发给 Bob。双方只获得协议约定的比较信息。

## 测试与实验

- 2 种 OT 选择以及错误分支的认证失败验证（不是完整安全性证明）。
- 3 位整数全部 64 种输入组合的 GC 电路测试（不经过 OT）。
- 6 组 4 位端到端测试（相等、大小、边界）。
- 8/16/32/64 位，每组 3 次的真实端到端性能测量，记录计算正确性、门数、OT 数、耗时和 JSON 字节数。
- wall_ms 包含进程创建、协议和进程结束；alice_ot_ms 与 bob_ot_ms 含对方等待且重叠，不得相加。
- payload_bytes 是双向 JSON 序列化有效负载，不含 IPC 或网络帧/TLS 等开销。不是公网流量。
- 3 次是初步实验；正式报告建议在实际 ECS 重复至少 10 次，说明环境并保留原始记录。

## 安全边界

本项目是教学实现，考虑半诚实参与方；不是经审计的密码库或生产级安全服务。
采用有限域 RFC 3526 group 14、256 位随机指数，AES-GCM 提供密文认证；
实现没有恒定时间保证、恶意参与方一致性证明、独立远程主机隔离或网络身份认证。
测试不能证明密码学安全；同机父进程知道输入，操作系统/主机管理员不在威胁模型内。
比较输出与多次自适应查询可能泄露信息。本项目仅使用合成数据。

## 文件

- yao_gc.py：电路构造、混淆与评估、DH OT、双进程协议与演示。
- test_yao.py：正确性和边界测试。
- benchmark.py：性能测量和记录。
- OPERATION.md：运行及待执行的华为云操作流程、录制建议。
- results/：开发环境实测证据。

## 参考

- 课程课件：第 5 章（2 选 1 OT）、第 6 章（原始 Yao GC 与百万富翁问题）。
- Chou & Orlandi, The Simplest Protocol for Oblivious Transfer, 2015, https://eprint.iacr.org/2015/267 （注意更新版对原论文安全性主张的修订；本项目不声称恶意安全）。
- RFC 3526 §3, https://www.rfc-editor.org/rfc/rfc3526.html
- 华为云 ECS 官方文档：https://support.huaweicloud.com/productdesc-ecs/zh-cn_topic_0013771112.html
