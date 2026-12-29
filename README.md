# 考卷轉無障礙報讀 HTML 技能 (`exam_to_tts_html`)

這是一個專為特教及視障學生設計的 AI 助理客製化技能（Skill）。當向 AI 助理提供考卷文字或圖片，並要求「幫我做成報讀HTML」、「考卷轉TTS」時，AI 會自動將試卷轉換為支援逐句點選、語音朗讀的單頁 HTML 檔案。

GitHub Repo：<https://github.com/chuoneone/exam_to_tts_html>

## 兩種版型
- **原卷排版**：畫面和紙本完全一樣，點哪句唸哪句（`layout_tts.py`，需要 Python 與 `pip install pymupdf pillow`）。
- **一題一頁**：字大、一次一題（`template.html`）。

開工時會先問要哪一種，並說明哪個較耗用量。

## 🌟 核心特色
1. **單頁無滾動設計 (Compact Layout)**：
   * 頂部採用極簡導覽列，整合了「上一題」、「題號切換」、「下一題」與「唸題目」控制項。
   * 「語音選擇」與「朗讀速度」摺疊於設定面板中，釋放縱向高度，避免學生在平板或手機上頻繁滑動。
2. **高精確度圖解轉譯 (OCR)**：
   * 圖形題的微觀結構、力圖箭頭、分子模型、表格數據及漫畫對話等，皆由 AI 進行精準解構並寫入 `preamble` 欄位，徹底杜絕無用的預留位置文字（如「請參閱試卷」）。
3. **鍵盤與螢幕閱讀器支援**：句子與選項可用 Tab 聚焦、Enter/空白鍵朗讀，左右方向鍵換題，換題時以 aria-live 宣告題號。
4. **題組優化 (Rule 4)**：
   * 題組引文與主圖描述僅會在「題組第一題」顯示與朗讀，後續題目自動設為 `null`，避免學生重複聽讀冗長文章。

---

## 🛠️ 安裝

最簡單的方式：直接到 Codex、Antigravity 或 Claude Code，貼上這句：

```text
安裝這個 skill：https://github.com/chuoneone/exam_to_tts_html.git
```

或貼上：

```text
安裝這個 skill chuoneone/exam_to_tts_html.git
```

工具會自動把 skill 安裝到正確位置。

### Claude Code 手動安裝

將整個資料夾（含 `SKILL.md` 與 `template.html`）放到 `~/.claude/skills/exam_to_tts_html/`（全域）或 `<專案>/.claude/skills/exam_to_tts_html/`（單一專案），重新開啟 session 即生效。

### 手動安裝（備用）

如果自動安裝失敗，再使用下面指令。

#### Windows PowerShell

直接貼上執行：

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex\skills" | Out-Null; git clone https://github.com/chuoneone/exam_to_tts_html.git "$env:USERPROFILE\.codex\skills\exam_to_tts_html"
```

#### macOS / Linux

直接貼上執行：

```bash
mkdir -p ~/.codex/skills && git clone https://github.com/chuoneone/exam_to_tts_html.git ~/.codex/skills/exam_to_tts_html
```

安裝後重新開啟 Codex，或開新對話，即可用這個 skill。觸發方式可以說：

```text
幫我把這份考卷做成報讀HTML
```

或：

```text
考卷轉TTS
```

### 更新已安裝的 skill

```bash
git -C ~/.codex/skills/exam_to_tts_html pull
```

Windows PowerShell 可用：

```powershell
git -C "$env:USERPROFILE\.codex\skills\exam_to_tts_html" pull
```

---

## 📄 授權與宣告

僅供教學使用。老師可以免費用來備課、上課，也可以依教學需要調整。

其他情形（例如參加比賽、公開改作、商業使用），請先來信取得同意：spedmix2025@gmail.com

詳見 [LICENSE](LICENSE) 與[使用條款](https://spedmix.com/terms)。

© 2026 spedmix
