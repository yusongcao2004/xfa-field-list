# xfa-field-list

[English](README.md) · 简体中文 · [Deutsch](README.de.md)

我用这个脚本在 XFA 表单里找出某个标签背后的字段名。它以只读方式打开一个本地 PDF，提取名为 `template` 的 XFA 数据包，并按模板顺序打印一个 UTF-8 JSON 数组。每一行包含字段路径、纯文本标签、控件类型和显式绑定引用。脚本会跳过存放已填写值的那个数据包。

## 运行示例

我用 Python 3.12.16 和 pypdf 6.21.4 测试过。示例使用带 `diff` 的 shell，并假定 `python3` 运行的就是那个 Python 环境。如有需要，在该环境中用 pip 安装 pypdf 6.21.4 版本。我在仓库根目录下生成一个只含一项窑炉设置的合成表单，列出它的字段，再把输出和预期的 JSON 比较。

```sh
python3 make_sample.py sample.pdf
python3 list_fields.py sample.pdf > actual.json
diff -u expected.json actual.json
```

标签为 `Target cone` 的字段路径是 `/firingPlan/targetCone`。比较成功时不输出任何内容。生成脚本需要一个新的输出文件名。要列出另一个 PDF 的字段，把它的路径传给 `list_fields.py`。包含空格的路径要加引号。

我在同一个目录下运行测试。

```sh
python3 -m unittest discover -s tests -v
```

## 局限

路径用斜杠把外层模板容器的名字和字段名连起来。它跳过没有名字的容器，没有名字的字段用 `[field]` 表示。重复的名字可能得到相同的路径。

缺失的元数据显示为 `null`。我从纯文本读取标签，绑定引用按原样复制。这个列表描述的是存储的模板。表单打开时由脚本创建的字段不在范围内。

一个受支持但没有字段的模板会输出 `[]`。遇到普通 PDF、加密 PDF、单数据流 XFA 表单，或没有 template 的数据包数组时，脚本会在标准错误上报错，并以状态 1 退出。我用合成文件做了测试。
