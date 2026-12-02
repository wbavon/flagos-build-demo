# Measured results

5 组测试全部通过，共 82 项，其中 33 项是在新容器中的重复验证。

| 测试组 | 通过 | 失败/跳过 | 测试用时 |
|---|---:|---:|---:|
| 门禁与负向验证 | 9 | 0 | 0.04 秒 |
| 全新容器安装验证 | 6 | 0 | 16.05 秒 |
| GPU JIT 与算子验证 | 33 | 0 | 28.63 秒 |
| 新容器重复验证 | 33 | 0 | 28.53 秒 |
| 双卡 AllReduce | 1 | 0 | 1.02 秒 |

GPU 验证覆盖 Triton Affine+ReLU 的实际编译执行，以及 FlagGems 的 add、mul、ReLU、sum、矩阵乘，与独立 CPU 结果对照。双卡 AllReduce 在 1、257、65536 个元素三种规模下各重复 3 次，逐元素检查结果。

CI → Daily → Weekly → Official 四阶段本地演练全部通过；四个标签的镜像配置 ID、全部 RootFS 层及大小一致。Official 重放未新增晋级记录。9 项门禁测试包含错误候选、跳级、零用例、跳过、过期、内容篡改等拒绝场景。


Image config ID: `sha256:ff831c90e710ec75f6ff41c3d7f7908e78c80967e92ce1c5aca1f280ee692e35`.

These are isolated local policy stages, not production SVT certification.

| Artifact | SHA256 |
|---|---|
| libflagcx.so | `cc1091c024a8060c810e31fb6d8ac6ceccd1f251d2c74c0cc23aa4d087554a5f` |
| flag_gems-5.4.0-py3-none-any.whl | `2a9c28db9ed3043639ffce316b88c8b50f34ab634d7bd8f038dd028f49019766` |
| flagtree-0.7.0+metax3.6-cp312-cp312-linux_x86_64.whl | `3aae27ff3d8c60819b7ee6fb017fa08f31eb41b5971f03cc242f3bf33cc0b288` |
| vllm_plugin_fl-0.3.0-py3-none-any.whl | `79e152a983666aa90c86cee9c9d0717fd88295dc5eae36ba0776e19aa81153dd` |
