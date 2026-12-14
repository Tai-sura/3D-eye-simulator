# 3D 眼球模擬器（HKDSE Physics × Biology）完整功能參考庫與防錯指南

> **用途**：本文件同時作為 **(1) 現有功能規格參考庫**、**(2) 歷次踩坑 Postmortem 紀錄** 與 **(3) AI Agent 開發／維護防錯守則**，可直接提供給任何接手開發、除錯或製作同類 3D STEM 互動模擬器的 AI Agent 閱讀。  
> **正式主程式**：[eye-v2.html](../eye-v2.html)（實測 `577,819 B` / `8,780` 行）  
> **自動化驗證腳本**：[verify_v2.py](../scripts/verify_v2.py)（實測 `85,751 B` / `1,066` 行）  
> **推廣部署目標**：`UniPlusEducation/promotion-tools`（`main` 分支，目錄 `cross-topic/3d-eye-simulator/`；公開頁面：`https://www.unipluseducation.com/ai-learning/humaneyesoptics`）

---

## 一、系統架構與實測基準（Live Baseline）

| 項目 | 實測規格 / 路徑 | 說明 |
|---|---|---|
| **單檔前端應用** | [eye-v2.html](../eye-v2.html)（`577,819 B`、`8,780` 行） | 原生 ES5/ES6 IIFE + Three.js，無構建步驟、可直接內嵌 Squarespace iframe 或 Cloudflare Pages |
| **3D 解剖模型** | `assets/human_eye.glb`（`864,112 B`，Draco 壓縮） | 16 部件解剖級左眼 GLB（`+X` 為顳側、沿 `x=0` 矢狀剖視）；透過 `file://` 開啟時自動降級為程序幾何眼（`modelMode = 'simple'`） |
| **雙語導覽音訊** | `audio/tour_zh/*.mp3` + `audio/tour_en/*.mp3`（16 檔、合計 `2,874,898 B`） | 第 1–8 段獨立 MP3（粵語女聲／英語男聲），支援 HTTP `Range` 拖放跳秒與 `speechSynthesis` 離線退場 |
| **3D 引擎與擴充** | `vendor/three/three.js`（r169 CommonJS、`1,315,715 B`）、`vendor/three/three-addons.js` | 由 `three.cjs` 更名為 `.js` 以確保 `application/javascript` MIME 與壓縮；離線零外部 CDN |
| **預設首屏狀態** | 250 mm 近物 + `A = 4.0 D` + 視網膜清晰對焦 | 開啟呈現左側「晶狀體放大 / 瞳孔肌 / 成像清晰度」PiP 視窗、置中剖視 3D 眼球及下方 2D 光線圖，右側控制面板預設隱藏，角落附醫療免責聲明 |
| **URL 深連結參數** | `?lang=zh\|en`、`?mode=full\|physics\|concave\|biology\|quiz`、`?eye=...`、`?pcase=only\|bifocal`、`?u=far\|inf\|near\|80`、`?u_mm=...`、`?ho=`、`?a=`、`?pupil=`、`?light=`、`?corr=1`、`?auto_acc=1`、`?raymode=`、`?labels=1`、`?panel=1\|0`、`?pip=1\|0`、`?pipmode=lens\|pupil\|view`、`?piporient=brain\|retina`、`?view=side\|iso\|lens\|front`、`?tour=1`、`?tstage=0..7` | 供 `site-check` 跨瀏覽器截圖、教師直接分享指定教案視角與 Playwright 自動化直達狀態 |
| **自動化觀測 API** | `window.__ready`、`window.__app`（含 `renderer`）、`window.__v2` | 提供狀態唯讀屬性、`setTourProgress`、`triggerTourAutoAdvance`、`simulateClick3d`、`getFoveaStats`、`getSpecDebug` 等供回歸驗證 |

---

## 二、現有全部功能與教學特色清單

### 1. 五大互動教學模式（`#modeTabs`）
1. **完整版（Full）**：整合解剖、視覺調節、瞳孔反射、視力缺陷矯正與物理薄透鏡雙欄對照。
2. **物理（Physics）**：聚焦物距 `u`、軸性眼模型（$n' = 1.336$、$L = 25 / 24 / 23\text{ mm}$）、`f` / `f′`、鏡片屈光度 $P = 1/f$、組合焦度 $1/f_l + 1/f_e$、未矯正遠近點虛像機制與雙焦眼鏡（Bifocal）。
3. **凹透鏡（Concave）**：專用 2D 發散透鏡實驗室（無 3D 眼球干擾），支援 `∞`、`>2f`、`2f`、`1.5f`、`f`、`<f` 區間與「恆成正立、縮小、同側虛像（$|v| \le |f|$）」驗證。
4. **生物（Biology）**：零計算直覺操作（`⚠ 未調節看近`、`看近 25 cm`、`看遠`、慢速 `0.5x–2.0x` 調節動畫）、雙病因切換（眼球過長/過短 vs 晶狀體過厚/過薄）、一鍵戴鏡動畫（`glassAnim`）、6 條眼外肌／23 個可點擊構造卡片及石原氏「74」色盲模擬。
5. **自測（Quiz · 方案 A 浮動卡）**：見 §2.5。

### 2. 3D 解剖精細結構與光學系統
- **解剖級左眼模型**：
  - 完整 **6 條眼外肌**（4 直肌＋上斜肌＋下斜肌），剖視時自動隱藏對側肌群以免遮擋視網膜與黃斑。
  - **虹膜拮抗肌**：內圈橙色環狀肌（強光收縮縮瞳至 `2.2 mm`）＋外圈青綠放射狀肌（弱光收縮擴瞳至 `6.5 mm`），`Pupil_Backplate` 嚴格置於虹膜後方防遮擋。
  - **黃斑與盲點考點**：黃斑位於顳側 `+X` 約 `5°` 視軸上（「中央凹密集視錐、幾乎無視桿；DSE 口訣黃斑視錐為主」）；視神經出口具中央動靜脈紋理（盲點可成像但無感光細胞、不產生神經脈衝）。
  - **視覺調節動態誇張表現**：`A = 0–15 D` 連動晶狀體厚度非線性增加（含 0 D 虛線輪廓對比＋輪廓強調曲線）、睫狀體紅橙發光＋懸韌帶由拉緊青線轉為鬆弛波紋（並於 UI 明確註明「形態已誇張示意，真人增厚約 20–25%」及「`15 D` 為教學上限」）。
- **物理光路與矯正眼鏡**：
  - **統一雙模型區分**：頂／底欄與面板並排區分 **`2D 薄透鏡 (n=1)`** 與 **`3D 眼玻璃體 (n'=1.336)`** 像距，並設 `#s3ThinBadge` 免責；離焦狀態下弱化口訣卡片為「僅薄透鏡規律示意，非視網膜清晰」，虛像（$u < f$）時改顯示「無法聚焦於視網膜」。
  - **單焦與雙焦 3D 眼鏡**：近視凹透鏡（虛像成於未矯正遠點）、遠視／單純老花凸透鏡（虛像成於未矯正近點）、**Case 2 近視＋老花 3D 雙焦眼鏡（Bifocal）**（上區凹透鏡看遠 $\infty$、下區凸透鏡子片看近 `25 cm`）；未對焦點虛線延展至虛擬遠／近點，物箭咀統一綠色、虛像統一紫色虛線箭咀。

### 3. 2D 互動光路畫布與自由縮放視窗
- **互動 2D 畫布（`#stage2d`）**：HiDPI 像素清晰渲染（`setupHiDPICanvas` 乘 `devicePixelRatio`）、滑鼠滾輪縮放（雙擊重設）、直接拖曳綠色物箭咀改變物距 $u$ 與物高 $h_o$、`u` 區間按鈕（`∞`、`25 cm`、`>2f`、`2f`、`1.5f`、`f`、`<f`）＋ `cm/mm` 刻度、點物 O／箭咀物切換，以及 `Thin Lens` vs `Correction` 雙視角。
- **三頁簽浮動放大窗（`#lensPip`）**：`Lens`（晶狀體剖面＋睫狀肌／懸韌帶／虹膜圖解）、`Pupil`（環狀與放射狀肌圓環儀表）、`View / Clarity`（即時模擬視網膜清晰度與模糊圓直徑 `blur_mm`，支援「大腦正立 ⇄ 視網膜 180° 倒立」與紅綠色盲疊加預覽）。
- **自由介面佈局**：側欄寬度（`#sideResizeBar`）、上下分割比例（`#s2SplitBar`）、放大窗尺寸與位置皆可自由拖曳與雙擊重設，三面板可獨立隱藏與還原。

### 4. 八段雙語 3D 電影導覽系統（`#tourOverlay`）
- **8 段課綱編排與時間**：
  1. `1/8 總覽`（15s ZH / 14s EN）— 前 `p < 0.125`（約 1.8 秒）展示全構造標籤速覽後平滑淡出，轉入光線順行聚光接力。
  2. `2/8 角膜折射`（12s / 9s）— 雙幕對照「角膜固定 ~2/3 (+43 D)」vs「晶狀體微調 ~1/3」，附帶空氣→角膜／房水→晶狀體 $\Delta n$ 3D 徽章、折射法線／偏折角與「水底看物 $n=1.33$」一鍵失焦示範。
  3. `3/8 晶狀體調節`（16s / 14s）— `A = 0 → 4 D` 動態變厚對焦，聯動左側晶狀體 PiP。
  4. `4/8 瞳孔反射`（15s / 15s）— 正面強光縮瞳 ↔ 弱光擴瞳轉場，聯動瞳孔肌 PiP。
  5. `5/8 視網膜與色覺`（19s / 19s）— 去雜亂（關閉 15 個全域標籤），呈現石原氏 74 即時切換（正常／紅色盲／綠色盲）與大腦正像切換。
  6. `6/8 視力缺陷`（19s / 16s）— 三幕自動編舞（第 1 幕近視戴凹透鏡 → 第 2 幕遠視戴凸透鏡 → 第 3 幕 3/4 斜角展示雙焦鏡看遠↔看近），頂部自動停靠（`.top-dock`）完全避讓 `#stage2d`。
  7. `7/8 光線三定律`（17s / 18s）— 對稱 $u = 2f$（`36 mm`）逐條開啟紅線 `Rule 1 (//→F′)`、綠線 `Rule 2 (O/N)`、橙線 `Rule 3 (F→//)` 與三線交會，附單線檢視捷徑。
  8. `8/8 放大縮小與反轉`（23s / 23s）— `∞ → >2f → 2f → f–2f → f → <f` 動態掃描，跨 $F$ 後紫色四性質全反轉橫幅強調，並附直達自測按鈕。
- **語音同步三重聚光標示（Spotlight System）**：
  - **發光聚光膠囊與引線（`#tourSpotLayer`）**：依當前旁白進度每次只顯示 1–2 個結構名稱與動作副標，並自動避讓 `#tourOverlay`、`#lensPip`、`#stage2d` 與 3D 光學標籤。
  - **3D 空間雙層脈衝光環（`tourSpotRings`）**：於器官／眼鏡／光軸焦點實時朝向鏡頭脈衝擴散。
  - **呼吸式發光與關鍵詞對比**：支援多器官陣列高亮（`ids`）與呼吸脈動，字幕區未啟動關鍵詞自動降為低對比灰階，鎖定當前講解詞。
- **可拖拉 8 章節時間軸（`#tourProgTrack`）與播放控制**：
  - 全程進度即時追蹤、7 條章節分隔線、滑鼠懸停章節預覽氣泡（`段名 · mm:ss`）。
  - 跨段拖放即時靜音舊音檔並切換 `tourAudioMeta` 至目標段 MP3 且等待 `loadedmetadata` 先定位再出聲（不閃播 `0:00`）。
  - 中／英文播放至第 8 段結尾時自動停止並將播放鈕轉為「↺ 重播／↺ Replay」，不自動重播回第 1 段；`Escape` 與結束按鈕透過 `tourSnapshot` 完整還原進入導覽前的眼型／視角／縮放狀態。

### 5. 方案 A 浮動自測系統（`#quizOverlay`）
- **無暗幕底部寬版浮動卡**：保留 3D 眼球完全高亮與自由旋轉點擊，並可拖拉卡片與自動避開下直肌取景。
- **雙題庫與雙語 DSE 科目標籤（`#quizLoTag`）**：8 題「點擊 3D 器官結構（`/ 8`）」＋ 10 題「3D 情境選擇題（2×2 網格、`/ 10`）」，每題標註 `Bio`、`Phy` 或 `Bio × Phy 跨科`。
- **完整評核體驗**：獨立作答狀態陣列 `quizState`（杜絕計分溢位）、可跳題圓點進度條 `#quizDots`、「← 上一題 / 下一題 / 查看成績」、自測時隱藏底部 `#examBanner` 防劇透、成績總結頁 `#quizSummary`（含得分百分比與點擊題目回跳 3D 情景複習），以及 `quizSnapshot` 關閉／`Esc` 狀態還原。

---

## 三、歷次中過的錯誤總整理（Postmortem Catalog，共 24 項）

以下全部條目均源自本專案 git 提交（`3ff296e` → `bde3daf`）與實測審查紀錄，依根因分為五大類：

### A. 光學模型與教學文案類
| # | 問題現象 | 根本原因 | 已實施的修正解法 |
|---|---|---|---|
| **A1** | 2D 與 3D 同屏顯示兩個不同像距 `v`（如 $u=2f$ 時 2D `36 mm`、眼 `48 mm`），且「等大實像」與「離焦 +24 mm」同時出現 | 2D 採用空氣薄透鏡（$n=1$），3D 採用含房水玻璃體眼模型（$n'=1.336$），舊介面未分欄且共用語意衝突 | 分欄標明 `2D 薄透鏡 (n=1)` vs `3D 眼玻璃體 (n'=1.336)`，掛載 `#s3ThinBadge` 並於離焦時將 `#mNat` 與口訣弱化為「僅薄透鏡規律示意」 |
| **A2** | 正常眼按自動調節後依然離焦、$u=80\text{ mm}$ 超出生理極限；且首屏開局即離焦 | `A_MAX` 或預設 $u$ 超出調節餘裕（$u=80\text{ mm}$ 需 $12.5\text{ D}$），或初始 `uObj=0.250` 卻將 `A` 設為 `0` | 調整 2D 畫布合理物距範圍，預設以 `u = 250 mm` 配 `A = 4.0 D` 清晰落於視網膜開場；若遠距亦設清晰態並以 UI 明註 `A_MAX = 15 D` 為教學上限 |
| **A3** | $u = \infty$ 時出現「極小點像・倒立」或凹透鏡寫成 `\|v\| < \|f\|`、且畫布無平行光束 | $u=\infty$ 共用有限物距成像性質模板與標籤分支（甚至 `F′` 點畫到物方 `f` 處） | $u=\infty$ 單獨分支寫「點像 @ F（無正倒）」、`Mag = —`，凹透鏡改寫 `\|v\| \le \|f\|`（於 $u=\infty$ 時 $v = -f$）並補齊平行光束、`F′` 正確錨定於 `n′/P` |
| **A4** | $u < f$ 時橙色 Rule 3 光線錯亂、頂部延展方向錯置，且虛像時離焦條顯示「離焦 `-60 mm`」 | $u < f$（成正立放大虛像）時 $F$ 在物與透鏡之間，Rule 3 未切換為「過 $F$ 射向透鏡上緣／反向延展」，且離焦公式硬套 `v - L` | 依 `u < f` 分段重寫主光線斜率與虛擬反向延長線幾何；虛像或 $v \le 0$ 時改為顯示「虛像：無法聚焦於視網膜」而非 `v - L` 負值 |
| **A5** | 生物「⚠ 未調節」模式（`u=250, A=0`）底部橫幅卻講「看遠物：睫狀肌舒張」；老花選單/側欄與遠視混淆 | 橫幅文案用 `state.A > 0.25` 判斷近／遠物，未先判斷 `curU`；文案曾同時將老花寫成「年老遠視」 | 先判斷 `curU === 'far'` 再判是否已調節；嚴格區分遠視（先天眼軸過短／屈光不足，無關年齡）與老花（年老晶狀體彈性下降），並更新「老花・看遠（清晰）」對應敘述 |
| **A6** | 黃斑稱「位於光軸且只含視錐細胞」、3D Mesh 誤畫在鼻側（`-X`）、且全頁無醫療免責及左眼方向標記 | 解剖文字沿用過度簡化詞句，Blender GLB 原始 `Fovea_Macula` 誤偏 `-X`、未補免責聲明及左右眼方位註明 | 更正黃斑位於顳側 `5°` 視軸、區分中央凹與黃斑周邊；移動並放大顳側黃斑貼片實測角度；補全頁首/側欄/自測醫療免責及 `左眼（+X 顳側）` 標示 |

### B. 3D 渲染、幾何與深度緩衝類
| # | 問題現象 | 根本原因 | 已實施的修正解法 |
|---|---|---|---|
| **B1** | 角膜緣（limbus）與睫狀體在特定角度嚴重 Z-fighting 閃爍 | `HumanEye` 半透明前後殼與內部構造頂點在 `x = 0` 剖面或交界半徑幾乎共面，且 `depthWrite` / `polygonOffset` 未分層 | 於三維幾何加入徑向/軸向微偏移、設定差別化的 `polygonOffset` 與嚴格調整透明殼體 `renderOrder` 及 `depthWrite` |
| **B2** | 導覽第 4 段擴瞳時黑色 `Pupil_Backplate` 突穿彩色虹膜外圍變成半邊黑圈（如附圖異常） | 對 3D 球面／厚圓盤 `Pupil_Backplate` 直接使用 `scale.setScalar(s)` 等比縮放，連 Z 軸厚度也一併放大穿透前方的 `Iris` 平面 | 改為僅對徑向 XY 縮放 **`scale.set(s, s, 1)`**，保留極薄的 `z` 軸並將背板固定置於虹膜背面後方（回歸驗證 `bp_z < 9.0`） |
| **B3** | 主控台報 Three.js 警告 `clearcoat is not a property of MeshStandardMaterial` | 將 `MeshPhysicalMaterial` 專屬屬性誤寫在一般 `MeshStandardMaterial` 上 | 改用正確材質類型或移除多餘屬性，消除 console 警告 |
| **B4** | 立體（iso）視角與側面視角下 `F′` 位置視覺錯位 | 計算 `F′` 3D 世界座標時 `rayX` 未同步考慮 GLB 左移／相機投影或立體視角投影差 | 將立體視角 `optLabLayer` 投影座標統一對齊實際 `rayX` 與光軸座標 |
| **B5** | 2D 畫布畫面發糊；Full 模式下點擊 3D 標籤（`labelsOn`）沒反應 | 2D Canvas 只用 CSS 像素未乘 `devicePixelRatio`；事件過濾或 `mode` 條件誤阻擋 Full 模式 `labChips` | 封裝 `setupHiDPICanvas()` 並於所有 2D 重繪使用；解除 Full 模式 `labels` 的錯誤鎖定限制 |

### C. 導覽時間軸、音畫同步與狀態機類
| # | 問題現象 | 根本原因 | 已實施的修正解法 |
|---|---|---|---|
| **C1** | 拖曳或點擊時間軸跳至他段（如第 1 段拖去 60% 第 6 段）後，畫面切段了但旁白卻繼續從頭重播舊段 `01-overview.mp3` | `pointerdown` 時先呼叫 `seekTourGlobal({ commitAudio: false })` 把 `tour.stageIndex` 改成目標段但用 `silent: true` 留下舊 `<audio>`；`pointerup` 再叫 `commitAudio: true` 時 `!changedStage` 變成 `true`，程式誤以為同一段而對舊 `<audio>` `seek(0)` 重播 | 新增 `tourAudioMeta = { stageIdx, lang, src }` 記錄實際載入音檔身分；`commitAudio` 時以 **`sameAudio` 全等檢查** 取代 `!changedStage`，跨段強制重建正確 MP3；並於 `pointerdown` 先暫停、跨段即 `stopTourAudio()` |
| **C2** | 跨段跳轉到某段中間位置（`startFrac > 0.005`）時，偶爾先閃播 `0:00` 開頭才跳秒 | `playTourAudio` 在新建 `<audio>` 後未等 `loadedmetadata` 就呼叫 `a.play()`，瀏覽器先從 `0:00` 解碼播放 | 當 `frac > 0.005 && a.readyState < 1` 時，先掛 `loadedmetadata` 完成 `a.currentTime` 定位後才執行 `a.play()` |
| **C3** | 第 6 段自動進場至第 7 段時，畫面殘留雙焦鏡片、虛擬近點標籤與強制調節力，把「凸透鏡三定律」弄成複合眼光路 | `Stage 7 (rayRules)` 在 `enter()` 有清狀態，但原本每幀 `choreo()` 依賴 `lastChoreoKey` 跳過重設，若自動進階觸發時序有異便無法防禦跨段洩漏 | 在所有階段 `choreo()` 開頭補齊防禦性狀態檢查（`Stage 7` 檢查 `curEye`/`FL`/`bifocalOn`/`s2ViewMode`）；`verify_v2.py` 加入 6→7 自動跳轉潔淨斷言 |
| **C4** | 第 8 段（最後一段）播畢後自動循環跳回第 1 段無限播放 | `tick()` 兩處自動進階分支（`tourEndWait <= 0` 與 `tour.elapsed >= dur`）無差別執行 `setTourStage(tour.stageIndex + 1)` 且有 `% length` 取餘回繞 | 新增 `isTourFinished()` 與 `finishTourAtEnd()`：於最末段結束時停播音訊、`playing = false`、停留於結尾並切換按鈕為「↺ 重播／↺ Replay」 |
| **C5** | 第 1、5 段預設展開 15 個標籤太雜亂；第 7 段 Rule 1 的「像方焦點 `F′`」聚光光環指錯到上方視網膜牆 | 第 1／5 段 `labelsOn = true` 常駐；第 7 段 `rayRules` 借用 `LAB_DEFS` 解剖的 `retina` 錨點（`y=+4.8`）充當光軸點 `F′` | 第 1 段改為 `p < 0.125`（~1.8s）速覽後經 `.tour-peek-fade` 平滑自動淡出；第 5 段關閉全標籤；為 `getOrganAnchor` 獨立實作光軸 3D 錨點 `'fp'`、`nodal'`、`'f_obj'`、`'img_pt'` |

### D. UI 版面、碰撞避讓、無障礙與跨模式狀態類
| # | 問題現象 | 根本原因 | 已實施的修正解法 |
|---|---|---|---|
| **D1** | 第 6 段雙焦聚光膠囊「雙焦眼鏡」接連撞到 `↑ 物點`、`正常近點` 與 `雙焦下區` 光學標籤 | (1) 錨點最初放上部 `y=+7.6` 與 `物點/正常近點` 搶位；(2) `layoutTourSpotlight()` 放在 `place()` 末尾執行，先於 `layoutOpticalLabels()` 更新 `.optTag` DOM 框，導致 `overlapsOpt()` 讀取舊座標而失效 | 把眼鏡錨點下移至 `y=-7.6`（遠離上方諸 tag），並將 `layoutTourSpotlight()` 移到 **`layoutOpticalLabels()` 完成後** 執行，配合縱＋橫雙向避讓偏移 |
| **D2** | 第 7 段光環與 SVG 圓點蓋住光軸上的 `F`、`F′` 與 `像點` 文字標籤 | `F`/`F′`/`像點` 原設定 `dy=+14` 垂直置中於圓心（而 `-100%` transform 令標籤恰好落在環內）；且 `#tourSpotLayer` (`z:4`) 蓋在 `#optLabLayer` (`z:3`) 上 | 將 `#optLabLayer` 提升至 **`z-index: 5`**，並將 `F` / `F′` / `像點` 下移至 `dy = 26–28 px` 移出內圈光環半徑之外 |
| **D3** | 自測卡片標題列「📝 3D 情境選擇題」被截成 `...`；舊版 2D 物距區間按鈕亮燈失效 | 全局 `.segRow button { flex: 1 }` 強迫寬度懸殊的兩鈕平分空間觸發 ellipsis；HTML `data-reg` 用 `'2f'/'3f'` 而 JS `classifyImaging` 回傳 `'eq_2f'/'gt_2f'` | 為 `#quizTypeSeg button` 指定 `flex: 0 0 auto; white-space: nowrap`；統一 `data-reg` 鍵值映射，確保每個區間即時反白 |
| **D4** | 由生物近視切往物理／完整版時殘留近視；自測時底部 `#examBanner` 直接劇透答案且多次重玩分數可破 10/10 | `switchMode` 未對離開隔離模式執行狀態重置；自測卡沒關掉 `#examBanner` 且僅靠單一 `qScore++` 累加、無「已作答表」 | 進入隔離或切換出 `biology`/`quiz` 時執行乾淨重置與 `quizSnapshot` 還原；加 `body.quiz-mode #examBanner { display: none!important }`；以每題陣列 `quizState` 重算總分並強制分母依題庫長度顯示 |
| **D5** | iPad `1180×820` 下 `#stage2d` 底部被裁切需內捲；全頁 `range` 缺 `aria-label` 與小於 `44×44 px` 觸控目標 | 2D 區內距＋表格展開撐高 `scrollHeight > clientHeight`；無障礙標籤缺失 | 緊湊化 `1180px` 邊距保證 `scrollH === clientH`；補齊全部 `8` 條 slider 的雙語 `aria-label`，以 padding 擴大觸控熱區並統一所有 `zonules` 為 `suspensory ligaments` |

### E. 資產、部署與測試工程類
| # | 問題現象 | 根本原因 | 已實施的修正解法 |
|---|---|---|---|
| **E1** | 本機部分伺服器回傳 `three.cjs` 為 `Content-Type: application/node` 且不壓縮 | 非標準 `.cjs` 副檔名未能命中靜態伺服器的 `.js` MIME 與 gzip 規則 | 原樣更名為 `vendor/three/three.js`（零內容改動），實測位元組與載入正常 |
| **E2** | 自動化測試「全過卻假安心」，漏掉雙 `v` 一致性與時間軸 MP3 實播驗證；或 16 次 HEAD `fetch` 拖過 Stage 1 長度導致偶發失敗 | 早期測試只檢查 console/DOM 存有，未驗證數值語意與 `tourAudioMeta` 實際音軌；`verify_v2.py` 在啟動導覽計時後才跑 16 個網路請求而超時跳至第 2 段 | 於 `verify_v2.py` 補齊光學數值、雙模型、Spotlight ID 與 `audioActualSrc` 斷言；在 Stage 1 測試前顯式點擊 `#tourPills [data-tidx="0"]` 重定段位 |
| **E3** | 共用 Repo 推送風險／無意覆寫同 Repo 的其他專案（如 `3d-projectile-lab`）或把暫存工具／舊 private repo 推上線 | `promotion-tools` 同時託管多個學科工具，且工作區內有 `archive-private` 舊遠端與 `/tmp`/`scratch` 產物 | 永遠先在 `promotion-tools` 執行 `git pull --ff-only origin main`、只定向複製 `eye-v2.html`、推送前檢查 `git diff --stat` 確認唯一異動檔後才 commit/push |

---

## 四、防錯工程規範（可直接交給其他 AI Agent 遵循的 Checklist）

### 1. 狀態管理與單一事實來源（SSOT）
- [ ] **禁止以派生理數反推業務狀態**：例如不得只看 `state.A > 0.25` 推測用戶在看近或看遠，必須直接讀取原始狀態 `curU`、`curEye`、`presbyCase`。
- [ ] **模式進出必做 Snapshot 與 Reset**：任何全螢幕體驗（導覽 `Tour`、自測 `Quiz`）進入時必須保存完整 `Snapshot`，退出或按 `Esc` 完整還原；由特定教學模式切往自由模式時，不可遺留上一模式的眼鏡度數或眼軸。
- [ ] **以資料集合取代累加器與硬編碼**：測驗分數必須從每題作答狀態陣列 `quizState` 即時 `reduce` 重算，分母一律取 `list.length`；選項 UI 禁止把等寬 `flex: 1` 套在長度不均的中英雙語分段鈕上。
- [ ] **防禦性跨段重設**：每個導覽段 `choreo()` 開頭都應核對前置不變量（眼型、透鏡模式、水下開關、鏡片有無），防止「自動跳段／拖拉跳轉」把上一段的視覺 props 帶進下一段。

### 2. 音訊、時間軸與動畫同步契約
- [ ] **音軌切換以實體元資料（`tourAudioMeta`）比對**：在 `pointerdown`（預覽）＋ `pointerup`（提交）的雙段架構中，嚴禁只用 `stageIndex` 前後比較判斷是否重載 `<audio>`，必須比較 `{ stageIdx, lang, src }`。
- [ ] **拖拉開始即斷音，段中跳轉必等 `loadedmetadata` 再 `play()`**：避免拖過章節邊界時的舊音殘留與遠端 MP3 搶播 `0:00` 開頭。
- [ ] **非循環式課程於最末段乾淨停下**：`tick()` 到達最後一章終點時顯式停止播放並轉為 `↺ 重播／Replay`，不以取餘 `%` 回繞回第 1 章。

### 3. 3D 幾何與疊層 UI 排版鐵則
- [ ] **平面或背板縮放禁止連 Z 軸一起放大**：虹膜／瞳孔背板等靠近前面幾何的物件只做 XY 縮放 `scale.set(s, s, 1)`。
- [ ] **光軸點與解剖點嚴格分家**：物理作圖關鍵點（$F$、$F′$、$O/N$、交會實像點）不得借用解剖構造的網格錨點，必須獨立投影光軸座標（如 `lastOptPts`）。
- [ ] **固定執行管線順序**：任何一幀的疊層定位必須嚴格遵循：
  `place()（更新相機） → layoutLabels()（解剖標籤） → layoutOpticalLabels()（計算所有 .optTag 螢幕矩形） → layoutTourSpotlight()（讀取最新 .optTag 進行避讓） → updateTourFx()（更新 3D 光環與呼吸脈衝）`
- [ ] **Z-Index 與偏移留白分層**：聚光 SVG 線／點（`z-index: 4`）不可蓋過純文字參考標記 `#optLabLayer`（`z-index: 5`）；`F`/`F′`/`像點` 標籤垂直偏移 `dy` 須大於聚光光環半徑（`>= 26 px`）。

### 4. 三層自動化驗收標準（缺一不可）
每次改動發布前，必須在**最後一次編輯之後**按順序跑完以下三關並確認全過：
1. **跨瀏覽器健檢（`site-check`）**：同時跑 Chromium 與 WebKit（`1440`、`1180`、`390`＋reduced-motion），確保 0 page/console errors、0 橫向溢出、0 空白 WebGL、frame time 平穩。
2. **純文字 Visual QA 審查（子代理讀圖）**：針對關鍵狀態截圖檢視（含 `sheet.jpg` 與互動狀態），人工或獨立審查子代理逐項核對有無文字截斷（`...`）、光環遮字、UI 與 3D 標籤或 `#lensPip`/`#stage2d`/`#tourOverlay` 重疊。
3. **領域語意 Playwright E2E（[verify_v2.py](../scripts/verify_v2.py)）**：不只測點擊不報錯，必須在真實 DOM/狀態 API 上驗證物理公式、2D/3D 對齊、Z 軸座標防穿幫、雙語同步、拖放時間軸後實際 `audioActualSrc`、第 8 段不循環，以及退出狀態還原。

### 5. 多工具共用 Repo 部署守則
- 測試期間禁止把兩個高併發 Playwright／`site-check` 腳本同時打在同一個單執行緒開發伺服器上，應使用 `concurrency: 1` 序列執行；完成驗收後立刻關閉 daemon。
- 推送推廣庫 `UniPlusEducation/promotion-tools` 時，**永遠執行 `git pull --ff-only origin main`**、僅複製目標檔案至 `cross-topic/3d-eye-simulator/`，並核對 `git diff --stat` 確認未波及同 Repo 其他工具；禁止推送任何實驗檔案或舊 private repo。
