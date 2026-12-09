# Miles 知识主页 · 维护与部署 SOP

> 线上地址：https://talitammd.github.io　仓库：`talitammd/talitammd.github.io`　本地目录：`/Users/songyiming/talitammd.github.io`

## 1. 站点怎么组织

一个文件夹 = 一个专题，专题里的一个 Markdown 文件 = 一篇文章。首页自动列出所有专题和文章。

```
talitammd.github.io/
├── 数据库/                      ← 专题文件夹（名字随意，建议用中文）
│   ├── _category.json           ← 专题信息：标题、一句话说明、排序
│   ├── MySQL索引.md             ← 文章
│   └── MySQL索引/               ← 这篇文章的图片放这里（可选）
├── Java并发/                    ← 再建一个专题就是这样
├── about.md                     ← 关于页
├── site.json                    ← 站点信息：名字、首页标题、自我介绍
├── _build/build.py              ← 生成脚本（不用改）
├── _template/                   ← 新建专题和文章时复制的模板
└── assets/style.css             ← 全站样式
```

## 2. 新增一篇文章

1. 复制模板：`cp _template/笔记模板.md 数据库/文章名.md`（文件名就是网址的一部分，建议简短）。
2. 打开文件，改开头的三行信息，然后在下面写正文：

   ```markdown
   ---
   title: MySQL 索引为什么用 B+ 树
   date: 2026-12-10
   description: 一句话摘要，会显示在首页和专题列表里。
   ---

   ## 小标题

   正文，用 Markdown 写。
   ```

3. 要放图片就新建一个和文章同名的文件夹（如 `数据库/文章名/`），图片放进去，正文里写 `![说明](图片名.png)`。
4. 运行 `python3 _build/build.py`，首页和专题页会自动更新。

## 3. 新增一个专题

1. 新建文件夹，例如 `Java并发/`。
2. 复制 `_template/_category.json` 到这个文件夹里，改成：

   ```json
   { "title": "Java 并发", "description": "线程、锁、并发容器、线程池", "order": 2 }
   ```

   `order` 是首页上的排列顺序，数字小的在前。
3. 按第 2 节往里面加文章，运行 `python3 _build/build.py`。

## 4. 修改、删除

- **改文章**：直接改 `.md` 文件，再运行 `python3 _build/build.py`。
- **删文章**：删掉 `.md` 文件（连同同名图片文件夹），再运行脚本，旧页面会自动清理。
- **改首页文案**：编辑 `site.json`，各字段对应首页上的位置：
  - `hero_lines`：首屏名字下面的三行介绍（列表，可增减）
  - `card_role`、`card_caption`：右侧卡片底部深色条里的两行字
  - `card_three`：右侧第三张浮动卡片的文字（专题数和文章数会自动计算）
  - `intro`：页面底部「关于」条里的一段话
  - `title`、`description`：浏览器标签标题和搜索摘要
- **改关于页**：编辑 `about.md`。
- **改样式**：编辑 `assets/style.css`，颜色、圆角、字体都集中定义在文件开头的 `:root` 里。

## 5. 本地预览

```bash
cd /Users/songyiming/talitammd.github.io
python3 _build/build.py
python3 -m http.server 8765
```

浏览器打开 http://127.0.0.1:8765 ，看完按 `Ctrl+C` 停掉。

不想开终端也可以：先运行 `python3 _build/build.py`，然后直接双击仓库里的 `index.html` 用浏览器打开，站内链接都能正常点击。

## 6. 发布上线

```bash
git status                 # 看改动范围，确认没有误删、没有带进内部资料
git add -A
git commit -m "新增笔记: xxx"
git push origin master     # 推到 master 即触发部署
```

推送后 1～3 分钟生效。打开线上地址并强制刷新（`Cmd + Shift + R`）。部署结果在仓库的 **Actions** 标签页，`pages-build-deployment` 变绿即成功。

首次发布前确认一次：仓库 **Settings → Pages** 里 Source 为 **Deploy from a branch**，分支 `master`，目录 `/ (root)`。

## 7. 回滚

```bash
git log --oneline -10        # 找到要撤销的提交
git revert <commit-id>       # 生成一笔反向提交，不改写历史
git push origin master
```

## 8. 注意事项

- **公网仓库**：不要提交公司内网链接、密钥、真实业务数据；项目复盘里的类名、表名用通用占位名。
- 以 `_` 开头的文件夹（`_build`、`_template`）和 `.json` 文件不需要手动改，也不要删。
- `数据库/` 里的两篇「示例」笔记只是演示写法，写自己的内容时可以删掉。
- Markdown 支持常用语法：标题、列表、代码块、表格、引用、图片、链接、粗体、斜体、行内代码。不支持脚注、数学公式等扩展语法。
