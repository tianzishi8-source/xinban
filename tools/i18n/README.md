# 界面中英切换的词表

- `extract.js`：从 index.html、leader.html 找出中文界面文字（跳过经文和词汇数据行），写成 strings.json。需要 `npm i acorn`。
- `en1.py`–`en4.py`：按 strings.json 的序号写英文翻译；不写的序号（经文、祷文、书卷缩写等）不翻译。
- `build.py`：把翻译和 `i18n.tpl.js` 合成仓库根目录的 `i18n.js`。

改了页面上的中文文字后：
1. `node extract.js ../../index.html ../../leader.html`（序号可能变化，先对照新旧 strings.json）
2. 在 en*.py 里补上新文字的翻译
3. `python3 build.py`，再跑 `tests/e2e/i18n_e2e.py`
没翻译到的文字会保持中文，不会出错。
