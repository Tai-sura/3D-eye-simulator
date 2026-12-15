import pathlib
from playwright.sync_api import sync_playwright

V2_HTTP = "http://127.0.0.1:8080/eye-v2.html"
V2_FILE = (pathlib.Path(__file__).resolve().parent.parent / "eye-v2.html").as_uri()

def assert_true(cond, msg):
    if not cond:
        raise AssertionError(msg)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    page = ctx.new_page()
    errors = []
    warns = []
    page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
    page.on("console", lambda msg: (errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else (warns.append(msg.text) if msg.type == "warning" else None)))

    page.goto(V2_HTTP, wait_until="networkidle")
    page.wait_for_function("window.__ready === true", timeout=20000)

    # 1. Default Full Mode (250 mm near preset + A=4.0 D sharp on retina + Lens Zoom open at lower-left above #stage2d + #sidePanel hidden)
    assert_true(page.evaluate("window.__v2.mode") == "full", "Expected default mode to be full")
    assert_true(not page.locator("#stage2d").is_hidden(), "Docked #stage2d should be visible in Full Mode")
    assert_true(page.locator("#concaveStage").is_hidden(), "Dedicated #concaveStage should be hidden in Full Mode")
    assert_true(page.locator("#sidePanel").is_hidden() and page.locator("#btnShowSideFloat").is_visible() and page.locator("#lensPip").is_visible(),
                "Expected default landing: #sidePanel hidden, #btnShowSideFloat & lower-left #lensPip visible")
    def_opt = page.evaluate("""() => {
      const pip = document.getElementById('lensPip').getBoundingClientRect();
      const s2 = document.getElementById('stage2d').getBoundingClientRect();
      return {
        u: window.__v2.state.m.u_mm, A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm,
        h: window.__v2.objH, uVal: document.getElementById('uValOut').innerText,
        regNear25: document.querySelector('#uRegimes button[data-reg="near25"]')?.classList.contains('on'),
        pill: document.getElementById('focusStatusPill').innerText,
        pillCls: document.getElementById('focusStatusPill').className,
        livePills: document.querySelectorAll('#s3LiveLine .livePill').length,
        liveHelpTitle: document.querySelector('#s3LiveLine .liveHelp')?.getAttribute('title') || '',
        pipTop: pip.top, pipBot: pip.bottom, s2Top: s2.top
      };
    }""")
    assert_true(abs(def_opt["u"] - 250.0) < 0.2 and abs(def_opt["A"] - 4.0) < 0.05 and abs(def_opt["def"]) < 0.05 and abs(def_opt["h"] - 14.5) < 0.1 and
                "25 cm" in def_opt["uVal"] and def_opt["regNear25"] and "sharp" in def_opt["pillCls"] and
                def_opt["livePills"] == 2 and "n′=1.336" in def_opt["liveHelpTitle"] and
                def_opt["pipTop"] >= 180 and def_opt["pipBot"] <= def_opt["s2Top"] + 4,
                f"Expected sharp default landing (250 mm, A=4.0 D, 2 livePills + tooltip, lower-left Lens PiP): {def_opt}")
    page.locator("#btnShowSideFloat").click()
    page.wait_for_timeout(80)
    # Clicking Play Accomm. from sharp A=4.0 D landing replays 0 -> 4.0 D and settles sharp on retina
    page.evaluate("window.__v2.setAccSpeed(2.0)")
    page.locator("#btnAutoAcc").click()
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    near_def_ac = page.evaluate("({ A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm, blur: window.__v2.state.m.blur_mm, pill: document.getElementById('focusStatusPill').className })")
    assert_true(abs(near_def_ac["def"]) < 0.05 and abs(near_def_ac["A"] - 4.0) < 0.1 and near_def_ac["blur"] < 0.02 and "sharp" in near_def_ac["pill"],
                f"Expected landing Auto-Acc replay at 250mm sharp on retina (A=4.0D): {near_def_ac}")
    page.evaluate("window.__v2.setAutoAcc(false, false); window.__v2.setA(0); window.__v2.setU('far')")
    # Item #1: 3D Iso F' label aligns tightly with projected retinal focal point at u=far (no 1-frame camera lag)
    page.locator('#viewSeg button[data-view="iso"]').click()
    page.wait_for_timeout(1200)
    iso_fp = page.evaluate("""() => {
      const T = window.THREE, cam = window.__app.camera;
      cam.updateMatrixWorld(true);
      const p = new T.Vector3(0.12, 0, -11.5).project(cam);
      const trueSx = ((p.x + 1) / 2) * window.innerWidth;
      const fpEl = Array.from(document.querySelectorAll('#optLabLayer .optTag')).find(e => e.textContent === 'F′');
      return { fpVis: !!(fpEl && !fpEl.hidden), tagSx: fpEl ? parseFloat(fpEl.style.left) : null, trueSx };
    }""")
    assert_true(iso_fp["fpVis"] and abs(iso_fp["tagSx"] - iso_fp["trueSx"]) <= 2.5,
                f"Expected 3D Iso F' label synced within 2.5px of projected retina F': {iso_fp}")
    page.evaluate("window.__v2.setView('side', false)")
    # Item #9: 2D n=1 vs 3D n'=1.336 medium note & Normal Auto-Acc on u=80mm (>2f)
    page.locator('#uRegimes button[data-reg="3f"]').click()
    page.wait_for_timeout(40)
    assert_true("介質不同" in page.locator("#s3LiveLine").inner_text(), f"Expected Item #9 dual-medium hint in #s3LiveLine: {page.locator('#s3LiveLine').inner_text()}")
    page.evaluate("window.__v2.setAccSpeed(2.0)")
    page.locator("#btnAutoAcc").click()
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    def_ac = page.evaluate("({ A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm, blur: window.__v2.state.m.blur_mm, pill: document.getElementById('focusStatusPill').className })")
    assert_true(abs(def_ac["def"]) < 0.05 and 12.0 <= def_ac["A"] <= 12.6 and def_ac["blur"] < 0.02 and "sharp" in def_ac["pill"],
                f"Expected Normal Auto-Acc sharp on retina (u=80mm): {def_ac}")
    # Also from ultra-close 2f preset (<66.7mm near point), clicking Play Accomm. recovers to u=80mm sharp on retina!
    page.locator('#uRegimes button[data-reg="2f"]').click()
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    page.locator("#btnAutoAcc").click()
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    rec_ac = page.evaluate("({ u: window.__v2.state.m.u_mm, A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm, blur: window.__v2.state.m.blur_mm, pill: document.getElementById('focusStatusPill').className })")
    assert_true(abs(rec_ac["u"] - 80.0) < 0.2 and abs(rec_ac["def"]) < 0.05 and rec_ac["blur"] < 0.02 and "sharp" in rec_ac["pill"],
                f"Expected Normal Auto-Acc from ultra-close 2f to focus sharply on retina at u=80mm: {rec_ac}")
    page.evaluate("window.__v2.setAutoAcc(false, false); window.__v2.setA(0); window.__v2.setAccSpeed(1.0); window.__v2.setObjectParams(80, 14.5)")
    assert_true(page.locator("#s3ThinBadge").is_visible() and "n=1" in page.locator("#s3ThinBadge").inner_text(),
                f"Expected #s3ThinBadge visible with n=1 model note: {page.locator('#s3ThinBadge').inner_text()}")
    assert_true(page.locator("#accCapNote").is_visible() and "15 D" in page.locator("#accCapNote").inner_text(),
                f"Expected #accCapNote schematic ceiling note visible: {page.locator('#accCapNote').inner_text()}")
    assert_true(page.locator("#mF").inner_text() == "18.0 / 24.0 mm", f"Expected dual f / f′ readout, got: {page.locator('#mF').inner_text()}")
    sp_fit = page.evaluate("""() => {
      const sp = document.getElementById('sidePanel');
      return { sh: sp.scrollHeight, ch: sp.clientHeight };
    }""")
    assert_true(sp_fit["sh"] <= sp_fit["ch"] + 2, f"Desktop #sidePanel overflow in Full mode: {sp_fit}")
    dup_ids = page.evaluate("""() => {
      const c = {};
      document.querySelectorAll('[id]').forEach(e => { c[e.id] = (c[e.id] || 0) + 1; });
      return Object.entries(c).filter(([, n]) => n > 1);
    }""")
    assert_true(len(dup_ids) == 0, f"Duplicate IDs: {dup_ids}")
    glb_cnt = page.evaluate("window.__v2.glbLoaded ? window.__v2.glbParts.length : -1")
    assert_true(glb_cnt == 16, f"Expected 16 GLB parts, got {glb_cnt}")
    # A1 Medical disclaimer, A3 Macula/Fovea flush & size, B1 8 sliders aria-label & aria-valuetext, D10 left eye tag
    assert_true("醫療診斷" in page.locator("#medNoteRx").inner_text() and "非醫療診斷" in page.locator("#titlePill").inner_text(),
                f"Expected A1 medical disclaimer in Full Mode: {page.locator('#medNoteRx').inner_text()} | {page.locator('#titlePill').inner_text()}")
    assert_true("左眼" in page.locator("#eyeSideTag").inner_text(), f"Expected D10 left eye label: {page.locator('#eyeSideTag').inner_text()}")
    fovea_stats = page.evaluate("window.__v2.getFoveaStats()")
    assert_true(fovea_stats is not None and 4.0 <= fovea_stats["ySpanMm"] <= 5.0 and fovea_stats["flushCutaway"],
                f"Expected A3 macula 4-5 mm diameter flush on Retina_Cutaway (no +X overhang): {fovea_stats}")
    sliders_aria = page.evaluate("""() => Array.from(document.querySelectorAll('input[type="range"]')).map(el => ({
      id: el.id, lbl: el.getAttribute('aria-label') || '', vtxt: el.getAttribute('aria-valuetext') || ''
    }))""")
    assert_true(len(sliders_aria) == 9 and all(s["lbl"] and s["vtxt"] for s in sliders_aria),
                f"Expected B1 all 9 sliders with aria-label and aria-valuetext: {sliders_aria}")
    # A2/A4/D9 HKDSE Biology 2019 Yellow spot (cones ONLY) & bcSpots wording check
    spots_txt = page.locator('[data-i18n="bcSpots"]').text_content()
    assert_true("黃斑只含視錐細胞" in spots_txt and "視網膜周邊" in spots_txt and "2019" in spots_txt,
                f"Expected HKDSE 2019 yellow spot (cones ONLY) wording in bcSpots: {spots_txt}")
    fovea_desc = page.evaluate("""() => {
      document.getElementById('btnLabels').click();
      const chip = Array.from(document.querySelectorAll('#labLayer .labChip')).find(c => c.innerText.includes('黃斑'));
      chip.click();
      const txt = document.getElementById('labCardBody').innerText;
      document.getElementById('btnLabels').click();
      return txt;
    }""")
    assert_true("視軸" in fovea_desc and "只含視錐細胞" in fovea_desc, f"Expected visual axis & HKDSE yellow spot note in fovea card: {fovea_desc}")
    cv_dims = page.evaluate("() => ({ w2d: document.getElementById('lens2dCanvas').width, h2d: document.getElementById('lens2dCanvas').height, vu1: document.getElementById('vuGraphCanvas'), vu2: document.getElementById('concaveVuCanvas'), ext: document.getElementById('extWrap'), bioExt: document.getElementById('bioExtWrap'), cyl: document.getElementById('cylRow'), veil: document.getElementById('veil'), eyeBtns: document.querySelectorAll('#physEyeSeg button').length, hasBioColor: !!document.getElementById('bioColorWrap'), hasFC: 'FC' in window.__v2 || 'setFC' in window.__v2 })")
    assert_true(cv_dims["w2d"] >= 1800 and cv_dims["h2d"] >= 240 and cv_dims["vu1"] is None and cv_dims["vu2"] is None, f"Expected high-DPI fluid 2D canvas without vu graphs: {cv_dims}")
    assert_true(cv_dims["ext"] is None and cv_dims["bioExt"] is None and cv_dims["cyl"] is None and cv_dims["veil"] is None and cv_dims["eyeBtns"] == 4 and cv_dims["hasBioColor"] and not cv_dims["hasFC"],
                f"Expected 4 eye buttons (normal/myopia/hyperopia/presbyopia) without astigmatism/cataract/extensions: {cv_dims}")

    # 1z. Draggable 3D/2D split handle (#s2SplitBar) resizes #stage2d, grows 2D canvas HiDPI height, and resets on dblclick
    s2_box0 = page.locator("#stage2d").bounding_box()
    bar_box = page.locator("#s2SplitBar").bounding_box()
    assert_true(bar_box is not None and bar_box["height"] >= 10, f"Expected visible #s2SplitBar handle: {bar_box}")
    page.mouse.move(bar_box["x"] + bar_box["width"] * 0.5, bar_box["y"] + bar_box["height"] * 0.5)
    page.mouse.down()
    page.mouse.move(bar_box["x"] + bar_box["width"] * 0.5, bar_box["y"] + bar_box["height"] * 0.5 - 120, steps=6)
    page.mouse.up()
    page.wait_for_timeout(80)
    s2_box1 = page.locator("#stage2d").bounding_box()
    h2d_tall = page.evaluate("document.getElementById('lens2dCanvas').height")
    assert_true(s2_box1["height"] >= s2_box0["height"] + 90 and h2d_tall >= cv_dims["h2d"] + 160,
                f"Expected #s2SplitBar drag up to enlarge #stage2d & HiDPI canvas: {s2_box0}->{s2_box1}, h2d {cv_dims['h2d']}->{h2d_tall}")
    page.locator("#s2SplitBar").dblclick()
    page.wait_for_timeout(80)
    s2_box2 = page.locator("#stage2d").bounding_box()
    assert_true(abs(s2_box2["height"] - s2_box0["height"]) <= 4,
                f"Expected #s2SplitBar dblclick to reset split height: {s2_box0['height']} vs {s2_box2['height']}")

    # 1y. 3D Labels button (#btnLabels) toggles anatomical labels visibly in Full Mode (default side view)
    page.locator("#btnLabels").click()
    lab_info = page.evaluate("""() => {
      const pip = document.getElementById('lensPip')?.getBoundingClientRect();
      const chips = Array.from(document.querySelectorAll('#labLayer .labChip')).filter(c => !c.hidden).map(c => c.getBoundingClientRect());
      const pipOverlap = pip ? chips.some(r => r.left < pip.right && r.right > pip.left && r.top < pip.bottom && r.bottom > pip.top) : false;
      return { on: window.__v2.labelsOn, hidden: document.getElementById('labLayer').hidden, cnt: (window.__v2Labels || []).length, ids: (window.__v2Labels || []).map(x => x.id), pipOverlap };
    }""")
    assert_true(lab_info["on"] and not lab_info["hidden"] and lab_info["cnt"] >= 9 and "lens" in lab_info["ids"] and "retina" in lab_info["ids"] and not lab_info["pipOverlap"],
                f"Expected #btnLabels to show >=9 anatomical 3D labels in Full Mode side view without overlapping #lensPip: {lab_info}")
    page.locator("#labLayer .labChip").first.click()
    assert_true(page.locator("#labCard").is_visible(), "Expected clicking a 3D label chip to open #labCard")
    page.locator("#btnLabels").click()
    assert_true((not page.evaluate("window.__v2.labelsOn")) and page.locator("#labLayer").is_hidden(),
                "Expected second #btnLabels click to hide 3D labels")

    # 1a. Near defocus consistency: u=250 mm, A=0 -> #physNote reflects defocus & compressed u label matches 250 mm
    page.evaluate("window.__v2.setObjectParams(250, 8)")
    page.wait_for_timeout(60)
    near_def_g = page.evaluate("window.__v2.s2Geom")
    phys_note_def = page.locator("#physNote").inner_text()
    assert_true(near_def_g["isScaledU"] and "250" in near_def_g["objLabel"] and "示意" in near_def_g["objLabel"] and near_def_g["imgLabel"] == "f<v₂D<2f",
                f"Expected compressed u=250 schematic labels: {near_def_g}")
    assert_true(("離焦" in phys_note_def or "未充分調節" in phys_note_def) and "平行光" not in phys_note_def,
                f"Expected #physNote to reflect near defocus at A=0, got: {phys_note_def}")

    # 1b. Lens Visibility Upgrades (1, 2, 3, 4, 6B) & accommodated #physNote consistency at A=4.0D
    assert_true(page.locator("#lensPip").is_visible() and page.locator("#btnLensPip").evaluate("el => el.classList.contains('on')"),
                "Expected #lensPip corner magnifier visible by default at 1440px")
    lens_dbg0 = page.evaluate("window.__v2.getLensDebug()")
    page.evaluate("window.__v2.setA(4.0)")
    lens_dbg4 = page.evaluate("window.__v2.getLensDebug()")
    pip_read4 = page.evaluate("() => ({ a: document.getElementById('pipABadge').innerText, t: document.getElementById('pipThickTxt').innerText })")
    phys_note_acc = page.locator("#physNote").inner_text()
    assert_true(abs(lens_dbg0["glbScaleZ"] - 1.0) < 0.01 and lens_dbg4["glbScaleZ"] >= 1.25 and lens_dbg4["glbOpacity"] > lens_dbg0["glbOpacity"] and lens_dbg4["guideVis"],
                f"Expected non-linear 3D lens bulge + higher opacity + visible contour at 4D: {lens_dbg0} -> {lens_dbg4}")
    assert_true("4.0" in pip_read4["a"] and "3.81" in pip_read4["t"], f"Expected Lens PiP metrics at 4.0D: {pip_read4}")
    assert_true("已調節" in phys_note_acc and "清晰" in phys_note_acc, f"Expected #physNote to reflect sharp accommodated focus at 4D, got: {phys_note_acc}")
    page.locator("#lensPipClose").click()
    assert_true(page.locator("#lensPip").is_hidden(), "Expected #lensPipClose to hide PiP")
    page.locator("#btnLensPip").click()
    assert_true(page.locator("#lensPip").is_visible(), "Expected #btnLensPip to reopen PiP")
    page.evaluate("window.__v2.setA(0)")

    # 1c. Dual-model u = 2f separation (v₂D=35.9 vs v眼=47.9), regime button highlight, .thinBadge fit, & vertical clipping notice
    page.evaluate("window.__v2.setUValue(36)")
    live_2f = page.locator("#s3LiveLine").inner_text()
    exam_2f = page.locator("#s3ExamLine").inner_text()
    mv_2f = page.locator("#mV").inner_text()
    mnat_2f = page.locator("#mNat").inner_text()
    reg_2f_on = page.locator('#uRegimes button[data-reg="2f"]').evaluate("el => el.classList.contains('on')")
    badge_fit = page.evaluate("() => { const b = document.getElementById('s3ThinBadge'); return { sw: b.scrollWidth, cw: b.clientWidth, txt: b.innerText }; }")
    assert_true(reg_2f_on, "Expected #uRegimes button[data-reg='2f'] highlighted at u=36")
    assert_true("v₂D=35.9" in live_2f and "口訣示意" in live_2f and "v眼=47.9" in live_2f and "離焦" in live_2f and mv_2f == "47.9 mm",
                f"Expected distinct 2D rule & 3D defocused v at u=36: live={live_2f}, mV={mv_2f}")
    assert_true("未對焦" in mnat_2f, f"Expected #mNat to qualify defocused eye at u=36: {mnat_2f}")
    assert_true("離焦" in exam_2f and "僅示意" in exam_2f, f"Expected #s3ExamLine schematic/defocus clarification at u=2f: {exam_2f}")
    assert_true(badge_fit["sw"] <= badge_fit["cw"] + 1 and "n′=1.336" in badge_fit["txt"], f"Expected untruncated #s3ThinBadge: {badge_fit}")

    # 1d. 25 cm physiological near-point button + Virtual image (u < f) cm readout, dual-context text, & Clarity PiP UX
    page.locator('#uRegimes button[data-reg="near25"]').click()
    near25_chk = page.evaluate("({ u: window.__v2.state.m.u_mm, out: document.getElementById('uValOut').innerText, on: document.querySelector('#uRegimes button[data-reg=\"near25\"]').classList.contains('on') })")
    assert_true(abs(near25_chk["u"] - 250) < 0.2 and "25 cm" in near25_chk["out"] and near25_chk["on"],
                f"Expected #uRegimes near25 preset to set u=250 mm (25 cm): {near25_chk}")

    page.evaluate("window.__v2.setUValue(10.8)")
    virt_pill = page.locator("#focusStatusPill").inner_text()
    virt_nat = page.locator("#mNat").inner_text()
    virt_exam = page.locator("#s3ExamLine").inner_text()
    virt_u_out = page.locator("#uValOut").inner_text()
    virt_m_u = page.locator("#mU").inner_text()
    reg_ltf_on = page.locator('#uRegimes button[data-reg="lt_f"]').evaluate("el => el.classList.contains('on')")
    assert_true("1.1 cm" in virt_u_out and "1.1 cm" in virt_m_u, f"Expected cm scale on u=10.8: uValOut={virt_u_out}, mU={virt_m_u}")
    assert_true(reg_ltf_on and "虛像" in virt_pill and "cm" in virt_pill and "極模糊" in virt_pill and "離焦" not in virt_pill,
                f"Expected virtual focus pill with cm & blur cue (no defocus mm) at u=10.8: pill={virt_pill}")
    assert_true("放大鏡虛像" in virt_nat and "無法成實像於視網膜" in virt_nat and "放大鏡" in virt_exam and "極度模糊" in virt_exam and "離焦" not in virt_exam,
                f"Expected dual-context magnifier vs human-eye notes at u=10.8: nat={virt_nat}, exam={virt_exam}")
    page.evaluate("window.__v2.setPipMode('view')")
    pip_zh = page.locator("#pipStateTxt").inner_text()
    page.evaluate("window.__v2.applyLang('en')")
    pip_en = page.locator("#pipStateTxt").inner_text()
    page.evaluate("window.__v2.applyLang('zh'); window.__v2.setPipMode('lens')")
    assert_true("過近" in pip_zh and "極度模糊" in pip_zh and "Too close" in pip_en and "Extreme blur" in pip_en,
                f"Expected intuitive Clarity PiP status text at u<f: zh={pip_zh}, en={pip_en}")
    page.evaluate("window.__v2.setA(4.0); window.__v2.setFL(4.0); window.__v2.setUValue(15.2);")
    r3_152 = page.evaluate("() => ({ vis: window.__v2.rayGroups.pRay3Vis })")
    assert_true(not r3_152["vis"], f"Expected out-of-aperture 3D Rule 3 ray hidden (no lightning zigzag) at u=15.2, A=4, FL=+4: {r3_152}")
    page.evaluate("window.__v2.setA(0); window.__v2.setFL(0); window.__v2.setObjectParams(10.8, 4);")
    r3_108 = page.evaluate("() => ({ vis: window.__v2.rayGroups.pRay3Vis, pts: window.__v2.rayGroups.getPRay3Pts() })")
    assert_true(r3_108["vis"] and len(r3_108["pts"]) == 9, f"Expected clean 3-vertex solid Rule 3 ray starting at object tip for u=10.8, ho=4: {r3_108}")

    page.evaluate("window.__v2.setObjectParams(26, 20)")
    clip_g = page.evaluate("window.__v2.s2Geom")
    assert_true(clip_g["vClipped"] and "截斷" in clip_g["imgLabel"], f"Expected vertical clip indicator at u=26, ho=20: {clip_g}")
    page.evaluate("window.__v2.setObjectParams(21.2, 20)")
    r_212 = page.evaluate("() => ({ p3Vis: window.__v2.rayGroups.pRay3Vis, p1: window.__v2.rayGroups.getPRay1Pts() })")
    assert_true((not r_212["p3Vis"]) and abs(r_212["p1"][-2] - (-14.0)) < 0.05,
                f"Expected out-of-aperture real pRay3 hidden and pRay1 aligned to clamped y=-14 at u=21.2, ho=20: {r_212}")
    page.evaluate("window.__v2.setObjectParams(250, 8)")

    # 2. Clean 3D Ray Separation: green object arrow present => axialBeamVis == False, principalVis/arrowsVis == True
    rg_init = page.evaluate("window.__v2.rayGroups")
    assert_true((not rg_init["axialBeamVis"]) and rg_init["principalVis"] and rg_init["arrowsVis"],
                f"Expected object rays ONLY when green object is present: {rg_init}")
    page.locator('#rayModeSeg button[data-raymode="beam"]').click()
    rg_beam = page.evaluate("window.__v2.rayGroups")
    assert_true(rg_beam["axialBeamVis"] and (not rg_beam["principalVis"]) and (not rg_beam["arrowsVis"]),
                f"Expected axial beam ONLY when switched to beam mode: {rg_beam}")
    page.locator('#rayModeSeg button[data-raymode="object"]').click()

    # 3. Slow-motion Auto-Accommodation playback (0.5x / 1x / 1.5x / 2.0x) & replay check
    page.locator('#accSpeedSeg button[data-speed="0.5"]').click()
    spd05 = page.evaluate("() => ({ spd: window.__v2.accSpeed, bioOn: document.querySelector('#bioAccSpeedSeg button.on')?.dataset.speed })")
    assert_true(spd05["spd"] == 0.5 and spd05["bioOn"] == "0.5", f"0.5x speed sync failed: {spd05}")
    page.locator('#accSpeedSeg button[data-speed="2"]').click()
    spd_sync = page.evaluate("() => ({ spd: window.__v2.accSpeed, bioOn: document.querySelector('#bioAccSpeedSeg button.on')?.dataset.speed })")
    assert_true(spd_sync["spd"] == 2.0 and spd_sync["bioOn"] == "2", f"2x speed sync failed: {spd_sync}")
    page.locator("#btnAutoAcc").click()
    page.wait_for_function("window.__v2.accAnim.active && window.__v2.state.A > 0.35 && window.__v2.state.A < 3.8", timeout=5000)
    ac_mid = page.evaluate("() => ({ anim: window.__v2.accAnim, A: window.__v2.state.A, txt: document.getElementById('btnAutoAcc').innerText })")
    assert_true(ac_mid["anim"]["active"] and 0.35 <= ac_mid["A"] <= 3.8 and "暫停" in ac_mid["txt"],
                f"Expected slow-motion intermediate accommodation mid-playback: {ac_mid}")
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    ac1 = page.evaluate("() => ({ on: window.__v2.autoAcc, A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm, pill: document.getElementById('focusStatusPill').className, txt: document.getElementById('btnAutoAcc').innerText })")
    assert_true(ac1["on"] and abs(ac1["A"] - 4.0) < 0.05 and abs(ac1["def"]) < 0.05 and "sharp" in ac1["pill"] and "重播" in ac1["txt"],
                f"Auto-accommodation completion at 250mm failed: {ac1}")
    page.locator("#btnAutoAcc").click()
    ac_rep = page.evaluate("window.__v2.accAnim")
    assert_true(ac_rep["active"] and ac_rep["fromA"] == 0 and abs(ac_rep["toA"] - 4.0) < 0.05, f"Replay check failed: {ac_rep}")
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)

    # Direct canvas pointer drag updates u & h0 and keeps autoAcc live-focusing onto retina!
    before_u = page.evaluate("window.__v2.state.m.u_mm")
    before_h = page.evaluate("window.__v2.objH")
    box = page.locator("#lens2dCanvas").bounding_box()
    g = page.evaluate("window.__v2.s2Geom")
    sx = box["x"] + g["objX"] * (box["width"] / g["W"])
    sy = box["y"] + g["objY"] * (box["height"] / g["H"])
    tx = box["x"] + (g["ox"] - g["fAbs"] * 2.2 * g["pxPerMm"]) * (box["width"] / g["W"])
    ty = box["y"] + (g["oy"] - 42) * (box["height"] / g["H"])
    page.mouse.move(sx, sy)
    page.mouse.down()
    page.mouse.move(tx, ty, steps=5)
    page.mouse.up()
    ac2 = page.evaluate("() => ({ u: window.__v2.state.m.u_mm, h: window.__v2.objH, A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm })")
    assert_true(abs(ac2["u"] - before_u) > 10 and ac2["h"] > before_h + 2 and ac2["A"] > 10,
                f"2D drag + auto-accommodation tracking failed: {ac2}")

    # 3b. 2D Canvas Wheel Zoom (scroll up = zoom in, scroll down = zoom out, dblclick = reset) & zoomed drag
    page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
    page.mouse.wheel(0, -240)
    page.wait_for_timeout(40)
    z_in = page.evaluate("() => ({ z: window.__v2.s2Zoom, px: window.__v2.s2Geom.pxPerMm })")
    assert_true(z_in["z"] > 1.12 and z_in["px"] > g["pxPerMm"] * 1.12, f"Expected wheel-up zoom in on #lens2dCanvas: {z_in}")
    # Zoomed drag remains accurate
    gz = page.evaluate("window.__v2.s2Geom")
    zsx = box["x"] + gz["objX"] * (box["width"] / gz["W"])
    zsy = box["y"] + gz["objY"] * (box["height"] / gz["H"])
    page.mouse.move(zsx, zsy); page.mouse.down()
    page.mouse.move(box["x"] + (gz["ox"] - gz["fAbs"] * 1.6 * gz["pxPerMm"]) * (box["width"] / gz["W"]), box["y"] + (gz["oy"] - 24) * (box["height"] / gz["H"]), steps=4)
    page.mouse.up()
    z_drag_u = page.evaluate("window.__v2.state.m.u_mm")
    assert_true(abs(z_drag_u - gz["fAbs"] * 1.6) < 0.8, f"Expected accurate u drag (~{gz['fAbs']*1.6:.1f}) while zoomed at {z_in['z']}: {z_drag_u}")
    page.mouse.wheel(0, 600)
    page.wait_for_timeout(40)
    z_out = page.evaluate("window.__v2.s2Zoom")
    assert_true(z_out < 1.0, f"Expected wheel-down zoom out on #lens2dCanvas: {z_out}")
    page.locator("#lens2dCanvas").dblclick()
    assert_true(page.evaluate("window.__v2.s2Zoom") == 1.0, "Expected dblclick reset on #lens2dCanvas")

    # Manual bio slider turns autoAcc off
    page.evaluate("window.__v2.setA(2.0)")
    assert_true(not page.evaluate("window.__v2.autoAcc"), "Manual setA should turn off autoAcc")

    # 4. u = inf Optical Consistency & Spectacle Lens Refraction Angle Verification
    page.evaluate("window.__v2.setA(0)")
    page.locator('#uRegimes button[data-reg="inf"]').click()
    inf_g = page.evaluate("window.__v2.s2Geom")
    mnat_inf = page.locator("#mNat").inner_text()
    row_inf = page.locator("#s3Tbody tr.on").inner_text()
    phys_note_inf = page.locator("#physNote").inner_text()
    assert_true(inf_g["isInf"] and inf_g["isPointImg"] and abs(inf_g["imgY"] - inf_g["oy"]) < 0.01,
                f"Expected point image on optical axis at u=inf: {inf_g}")
    assert_true("@ F" in inf_g["imgLabel"] and "v₂D = f" in inf_g["imgLabel"] and "F′" not in inf_g["imgLabel"] and "f′" not in inf_g["imgLabel"],
                f"Expected air thin-lens F / v2D=f label without F′/f′ at u=inf: {inf_g}")
    assert_true("倒立" not in mnat_inf and "倒立" not in row_inf, f"Point image should not claim inverted: mNat={mnat_inf}, row={row_inf}")
    assert_true(page.locator("#mMag").inner_text() == "—", f"Expected D7 mag='—' at u=inf, got: {page.locator('#mMag').inner_text()}")
    assert_true("平行光" in phys_note_inf and "清晰" in phys_note_inf, f"Expected crisp parallel note at u=inf, A=0: {phys_note_inf}")

    page.locator('#physEyeSeg button[data-eye="myopia"]').click()
    assert_true(page.locator("#presbySubRow").is_hidden(), "Expected #presbySubRow hidden when eye is myopia")
    page.locator('#btnCorrectLens').click()
    page.wait_for_timeout(100)
    myopia_corr = page.evaluate("""() => {
      let cones = 0, lensVis = false;
      window.__app.scene.traverseVisible(o => {
        if (o.isMesh && o.geometry?.type === 'ConeGeometry') cones++;
        if (o.type === 'Group' && o.userData?.cvx) lensVis = true;
      });
      return { defocus: window.__v2.state.m.defocus_mm, FL: window.__v2.FL, cones, lensVis, axialPts: window.__v2.rayGroups.getAxial0Pts().length, spec: window.__v2.getSpecDebug(), s2Mode: window.__v2.s2ViewMode, combVis: !document.getElementById('combPowerRow').hidden };
    }""")
    assert_true(abs(myopia_corr["defocus"]) < 0.05 and myopia_corr["FL"] < 0 and myopia_corr["lensVis"] and myopia_corr["cones"] >= 10,
                f"Myopia 1-click lens check failed: {myopia_corr}")
    assert_true(myopia_corr["spec"]["specVirtVis"] and myopia_corr["spec"]["activeVirtKind"] == "farPt" and abs(myopia_corr["spec"]["farPtCm"] - 44.9) < 0.2 and myopia_corr["s2Mode"] == "corr" and myopia_corr["combVis"],
                f"Expected Myopia virtual image at uncorrected far point (~44.9 cm), Combined Power row, & 2D correction diagram: {myopia_corr}")
    assert_true(myopia_corr["spec"]["virtInViewport"] and myopia_corr["spec"]["specVirtTagVis"] and myopia_corr["spec"]["specVirtClearOfPip"] and myopia_corr["spec"]["virtArrowVis"],
                f"Expected Myopia 3D virtual arrow + label inside 1440px viewport & clear of lensPip: {myopia_corr['spec']}")

    # 4b. Hyperopia near-point virtual image + Presbyopia Case 1 (Convex) & Case 2 (Bifocal)
    page.locator('#physEyeSeg button[data-eye="hyperopia"]').click()
    page.locator('#btnCorrectLens').click()
    page.wait_for_timeout(100)
    hyper_corr = page.evaluate("() => ({ def: window.__v2.state.m.defocus_mm, spec: window.__v2.getSpecDebug(), s2: window.__v2.s2Geom })")
    assert_true(abs(hyper_corr["def"]) < 0.08 and hyper_corr["spec"]["specVirtVis"] and hyper_corr["spec"]["activeVirtKind"] == "nearPt" and hyper_corr["spec"]["nearPtCm"] > 60,
                f"Expected Hyperopia virtual image at uncorrected near point (>60 cm): {hyper_corr}")

    page.locator('#physEyeSeg button[data-eye="presbyopia"]').click()
    assert_true(page.locator("#presbySubRow").is_visible(), "Expected #presbySubRow visible in Presbyopia mode")
    page.locator('#btnCorrectLens').click()
    page.wait_for_timeout(100)
    presby1 = page.evaluate("() => ({ def: window.__v2.state.m.defocus_mm, fl: window.__v2.FL, spec: window.__v2.getSpecDebug() })")
    assert_true(abs(presby1["def"]) < 0.08 and presby1["fl"] > 1.8 and presby1["spec"]["activeVirtKind"] == "nearPt" and abs(presby1["spec"]["nearPtCm"] - 50.0) < 0.2,
                f"Presbyopia Case 1 convex check failed: {presby1}")

    page.locator('#presbySubRow button[data-pcase="bifocal"]').click()
    page.locator('#btnCorrectLens').click()
    page.wait_for_timeout(100)
    page.evaluate("window.__v2.setU('far')")
    bf_far = page.evaluate("() => ({ def: window.__v2.state.m.defocus_mm, fl: window.__v2.FL, spec: window.__v2.getSpecDebug() })")
    assert_true(abs(bf_far["def"]) < 0.08 and bf_far["fl"] < -0.9 and bf_far["spec"]["bifocalVis"] and bf_far["spec"]["activeVirtKind"] == "farPt" and abs(bf_far["spec"]["farPtCm"] - 97.6) < 0.5,
                f"Bifocal Far (upper diverging zone) check failed: {bf_far}")
    page.evaluate("window.__v2.setU('near'); window.__v2.setView('iso', false)")
    page.wait_for_timeout(120)
    bf_near = page.evaluate("() => ({ def: window.__v2.state.m.defocus_mm, fl: window.__v2.FL, spec: window.__v2.getSpecDebug() })")
    assert_true(abs(bf_near["def"]) < 0.08 and bf_near["fl"] > 1.5 and bf_near["spec"]["bifocalVis"] and bf_near["spec"]["activeVirtKind"] == "nearPt" and abs(bf_near["spec"]["nearPtCm"] - 44.9) < 0.5,
                f"Bifocal Near (lower converging zone) check failed: {bf_near}")
    assert_true(bf_near["spec"]["virtInViewport"] and bf_near["spec"]["specVirtTagVis"] and bf_near["spec"]["specVirtClearOfPip"] and bf_near["spec"]["virtArrowVis"] and bf_near["spec"]["nearObjArrowVis"],
                f"Expected Bifocal iso 3D virtual & near object arrows inside 1440px viewport & clear of lensPip: {bf_near['spec']}")

    # 4b-bis. Option C: Correction 2D Point O vs Arrow toggle + Near 25cm button u-proximity highlight
    page.evaluate("window.__v2.setView('side', false)")
    page.locator('#physEyeSeg button[data-eye="normal"]').click()
    page.locator('#s2ModeSeg button[data-s2mode="lens"]').click()
    assert_true(page.locator('#corrObjSeg').is_hidden() and not page.locator('#stage2d .s2HeightGrp').evaluate("el => el.classList.contains('muted')"),
                "Expected #corrObjSeg hidden and Height h0 unmuted in Thin Lens mode")
    page.locator('#btnBioNear').click()
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    near_ok = page.evaluate("""() => ({
      u: window.__v2.state.m.u_mm,
      def: window.__v2.state.m.defocus_mm,
      nearOn: document.getElementById('btnBioNear').classList.contains('bio-on'),
      farOn: document.getElementById('btnBioFar').classList.contains('bio-on')
    })""")
    assert_true(abs(near_ok["u"] - 250) < 0.2 and abs(near_ok["def"]) < 0.15 and near_ok["nearOn"] and not near_ok["farOn"],
                f"Expected #btnBioNear click -> u=250mm sharp + bio-on highlight: {near_ok}")
    page.evaluate("window.__v2.setUValue(46.4)")
    assert_true(not page.locator('#btnBioNear').evaluate("el => el.classList.contains('bio-on')"),
                "Expected #btnBioNear NOT highlighted when u moved to 46.4 mm away from 250 mm")

    page.locator('#s2ModeSeg button[data-s2mode="corr"]').click()
    page.wait_for_timeout(80)
    corr_pt = page.evaluate("""() => ({
      segVis: !document.getElementById('corrObjSeg').hidden,
      style: window.__v2.corrObjStyle,
      geom: window.__v2.s2Geom,
      hoMuted: document.querySelector('#stage2d .s2HeightGrp').classList.contains('muted'),
      tip: document.getElementById('s2DragTip').innerText
    })""")
    assert_true(corr_pt["segVis"] and corr_pt["style"] == "point" and corr_pt["geom"]["corrObjStyle"] == "point" and
                abs(corr_pt["geom"]["rayOriginY"] - corr_pt["geom"]["oy"]) < 0.01 and corr_pt["hoMuted"] and
                ("拖曳綠色箭咀" not in corr_pt["tip"] and "Drag green arrow" not in corr_pt["tip"]),
                f"Expected Correction Point O mode defaults with axis origin & muted Height h0: {corr_pt}")

    page.locator('#corrObjSeg button[data-corrobj="arrow"]').click()
    page.evaluate("window.__v2.setObjHeight(4)")
    arr_low = page.evaluate("() => ({ style: window.__v2.corrObjStyle, geom: window.__v2.s2Geom, hoMuted: document.querySelector('#stage2d .s2HeightGrp').classList.contains('muted') })")
    page.evaluate("window.__v2.setObjHeight(18)")
    arr_hi = page.evaluate("window.__v2.s2Geom")
    assert_true(arr_low["style"] == "arrow" and arr_low["geom"]["corrObjStyle"] == "arrow" and not arr_low["hoMuted"] and
                arr_low["geom"]["rayOriginY"] < arr_low["geom"]["oy"] - 8 and arr_low["geom"]["imgTipY"] > arr_low["geom"]["oy"] + 6 and
                arr_hi["rayOriginY"] < arr_low["geom"]["rayOriginY"] - 4,
                f"Expected Correction Arrow mode ray origin at green tip scaling with h0 & inverted real image: low={arr_low}, hi={arr_hi}")

    for sc_cmd in [
        "window.__v2.setEye('hyperopia'); window.__v2.applyOneClickCorrection();",
        "window.__v2.setEye('myopia'); window.__v2.applyOneClickCorrection();",
        "window.__v2.setEye('presbyopia'); window.__v2.setPresbyCase('bifocal'); window.__v2.applyOneClickCorrection(); window.__v2.setU('far');",
        "window.__v2.setU('near');"
    ]:
        page.evaluate(sc_cmd)
        page.wait_for_timeout(40)
        g_sc = page.evaluate("window.__v2.s2Geom")
        assert_true(g_sc["corrObjStyle"] == "arrow" and g_sc["imgTipY"] > g_sc["oy"] + 6, f"Arrow mode scenario failed after '{sc_cmd}': {g_sc}")
    page.locator('#corrObjSeg button[data-corrobj="point"]').click()

    # 4c. Lens Zoom Clarity Preview toggle, orientation flip, and pupil DOF blur check
    page.locator('#pipModeSeg button[data-pip="view"]').click()
    assert_true(page.evaluate("window.__v2.pipMode") == "view" and page.locator('#pipOrientBtn').is_visible(),
                "Expected #pipModeSeg view mode active & #pipOrientBtn visible")
    assert_true("b =" in page.locator('#pipThickTxt').inner_text(), f"Expected 'b =' in #pipThickTxt: {page.locator('#pipThickTxt').inner_text()}")
    page.locator('#pipOrientBtn').click()
    assert_true(page.evaluate("window.__v2.pipOrient") == "retina", "Expected #pipOrientBtn toggle to 'retina'")
    page.locator('#physEyeSeg button[data-eye="myopia"]').click()
    page.evaluate("window.__v2.setU('far'); window.__v2.setFL(0); window.__v2.setPupil(2.2)")
    b_bright = page.evaluate("window.__v2.state.m.blur_mm")
    page.evaluate("window.__v2.setPupil(6.5)")
    b_dim = page.evaluate("window.__v2.state.m.blur_mm")
    assert_true(b_bright > 0.1 and b_dim > b_bright * 2.0, f"Expected pupil DOF blur scaling (b_bright={b_bright}, b_dim={b_dim})")
    page.evaluate("window.__v2.setPupil(4.0); window.__v2.setPipMode('lens'); window.__v2.setPipOrient('brain')")

    page.evaluate("window.__v2.setView('side', false)")
    page.locator('#s2ModeSeg button[data-s2mode="lens"]').click()
    page.locator('#physEyeSeg button[data-eye="myopia"]').click()
    page.evaluate("window.__v2.setRayDisplayMode('object')")

    page.evaluate("window.__v2.setUValue(45)")
    page.evaluate("window.__v2.doAutoFix()")
    myo_near_fl = page.evaluate("window.__v2.FL")
    assert_true(myo_near_fl < -1.0 and myo_near_fl > -4.0, f"Expected concave myopia Rx ~ -2.29 D even at u=45mm, got {myo_near_fl}")
    page.evaluate("window.__v2.setUValue(250)")
    page.evaluate("window.__v2.setFL(-4.0)")
    pray1_pts = page.evaluate("window.__v2.rayGroups.getPRay1Pts()")
    assert_true(len(pray1_pts) == 12, f"Expected 4 vertices (12 floats) on spectacle-bent pRay1, got {len(pray1_pts)}: {pray1_pts}")
    assert_true(abs(pray1_pts[7]) > abs(pray1_pts[4]) + 0.1,
                f"Concave glasses did not diverge pRay1 outward from zSpec to cornea: ySpec={pray1_pts[4]}, yCornea={pray1_pts[7]}")

    # 5. Dedicated Concave Lens Tab: 3D eye hidden, u=inf & |v|<=|f| consistency, direct drag, Myopia Rx cross-link
    page.locator('#modeTabs button[data-mode="concave"]').click()
    page.wait_for_timeout(120)
    assert_true(page.locator("#c").is_hidden() and page.locator("#stage2d").is_hidden() and not page.locator("#concaveStage").is_hidden(),
                "Concave mode should hide 3D eye (#c) and #stage2d and show #concaveStage")
    assert_true(("-" in page.locator("#cmV").inner_text() or "−" in page.locator("#cmV").inner_text()) and
                ("-" in page.locator("#cmP").inner_text() or "−" in page.locator("#cmP").inner_text()),
                f"Expected negative v and P in Concave Lab: v={page.locator('#cmV').inner_text()}, P={page.locator('#cmP').inner_text()}")
    assert_true(page.locator('[data-i18n="kVCcv"]').inner_text() == "像距 v" and page.locator('[data-i18n="kFCcv"]').inner_text() == "焦距 f",
                f"Expected Item #5 Concave metric keys without 3D eye label: {page.locator('[data-i18n=\"kVCcv\"]').inner_text()} | {page.locator('[data-i18n=\"kFCcv\"]').inner_text()}")
    assert_true("|v| ≤ |f|" in page.locator("#ccvDseNote").inner_text(), f"Expected |v| ≤ |f| in Concave DSE note: {page.locator('#ccvDseNote').inner_text()}")

    page.locator('#ccvURegimes button[data-reg="inf"]').click()
    assert_true(page.evaluate("window.__v2.ccvState.u === Infinity && window.__v2.ccvState.isInf === true && window.__v2.ccvState.geom.hasInfBundle === true && document.getElementById('ccvUSlider').getAttribute('aria-valuetext') === '∞'"),
                f"Expected ccvState.u === Infinity, aria-valuetext='∞', and hasInfBundle === true at u=inf: {page.evaluate('window.__v2.ccvState')}")
    ccv_inf_line = page.locator("#ccvLiveLine").inner_text()
    ccv_inf_nat = page.locator("#cmNat").inner_text()
    assert_true(page.locator("#cmMag").inner_text() == "—", f"Expected D7 concave mag='—' at u=inf, got: {page.locator('#cmMag').inner_text()}")
    assert_true("|v| = |f|" in ccv_inf_line and "|v| < |f|" not in ccv_inf_line and "正立" not in ccv_inf_nat,
                f"Expected |v| = |f| and no '正立' at Concave u=inf: live={ccv_inf_line}, nat={ccv_inf_nat}")

    page.locator('#ccvURegimes button[data-reg="2f"]').click()
    ccv_before = page.evaluate("window.__v2.ccvState")
    cbox = page.locator("#concaveCanvas").bounding_box()
    cg = ccv_before["geom"]
    csx = cbox["x"] + cg["objX"] * (cbox["width"] / cg["W"])
    csy = cbox["y"] + cg["objY"] * (cbox["height"] / cg["H"])
    ctx2 = cbox["x"] + (cg["ox"] - cg["fAbs"] * 1.2 * cg["pxPerMm"]) * (cbox["width"] / cg["W"])
    cty2 = cbox["y"] + (cg["oy"] - 14 * cg["hoScale"]) * (cbox["height"] / cg["H"])
    page.mouse.move(csx, csy); page.mouse.down(); page.mouse.move(ctx2, cty2, steps=5); page.mouse.up()
    ccv_after = page.evaluate("window.__v2.ccvState")
    assert_true(abs(ccv_after["u"] - ccv_before["u"]) > 3 and ccv_after["ho"] > ccv_before["ho"] + 1,
                f"Concave canvas drag failed: {ccv_before} -> {ccv_after}")
    page.mouse.move(cbox["x"] + cbox["width"] * 0.5, cbox["y"] + cbox["height"] * 0.5)
    page.mouse.wheel(0, -240)
    page.wait_for_timeout(40)
    assert_true(page.evaluate("window.__v2.ccvZoom") > 1.12, f"Expected wheel-up zoom in on #concaveCanvas: {page.evaluate('window.__v2.ccvZoom')}")
    page.locator("#concaveCanvas").dblclick()
    assert_true(page.evaluate("window.__v2.ccvZoom") == 1.0, "Expected dblclick reset on #concaveCanvas")
    page.locator("#btnJumpMyopiaFix").click()
    page.wait_for_timeout(100)
    assert_true(page.evaluate("window.__v2.mode === 'physics' && window.__v2.eye === 'myopia' && window.__v2.FL < 0") and not page.locator("#c").is_hidden(),
                "Jump from Concave Lab to 3D Myopia Rx failed")

    # 6. Biology (PDF Upgrades: 24 organs, zero-maths Bio 2D Ray Stage, Dual-Cause, Play Glasses, 3-tab PiP, Deutan, Panel Hide/Restore)
    page.locator('#modeTabs button[data-mode="biology"]').click()
    page.wait_for_timeout(180)
    bio_state = page.evaluate("""() => {
      const ids = new Set();
      window.__app.scene.traverse(o => { if (o.isMesh && o.userData && o.userData.organId) ids.add(o.userData.organId); });
      const sideTxt = document.getElementById('sidePanel').innerText;
      return {
        s2Vis: !document.getElementById('stage2d').hidden,
        bio2dBarVis: !document.getElementById('bio2dBar').hidden,
        cVis: !document.getElementById('c').hidden,
        hasDiopter: /\\d\\.\\d\\s*D\\b/.test(sideTxt),
        hasMm: /\\d\\s*mm\\b/.test(sideTxt),
        organCount: ids.size,
        pipTabs: Array.from(document.querySelectorAll('#pipModeSeg button')).map(b => b.dataset.pip)
      };
    }""")
    assert_true(bio_state["s2Vis"] and bio_state["bio2dBarVis"] and bio_state["cVis"] and not bio_state["hasDiopter"] and not bio_state["hasMm"],
                f"Expected zero-maths Biology mode with Bio 2D Ray Stage visible: {bio_state}")
    assert_true(page.locator('#corrObjSeg').is_hidden() and page.evaluate("window.__v2.s2Geom?.corrObjStyle === 'point'"),
                "Expected #corrObjSeg hidden and Point O diagram forced in Biology mode")
    assert_true(bio_state["organCount"] >= 23 and bio_state["pipTabs"] == ["lens", "pupil", "view"],
                f"Expected 23 anatomical pickable organIds (post-568cd4c) & 3 PiP tabs: {bio_state}")
    page.evaluate("window.__v2.setU('near')")
    page.locator("#btnBioAutoAcc").click()
    page.wait_for_function("!window.__v2.accAnim.active", timeout=8000)
    assert_true(page.evaluate("window.__v2.autoAcc && Math.abs(window.__v2.state.A - 4.0) < 0.15"), "Bio Auto-Focus playback button failed")

    page.locator("#bio2dBar button[data-bscene='near_unacc']").click()
    page.wait_for_timeout(80)
    unacc_bn = page.locator("#examBanner").inner_text()
    assert_true("未調節" in unacc_bn and "視網膜後方" in unacc_bn and "看遠物" not in unacc_bn,
                f"Expected Item #2 Biology unaccommodated near banner (not distant banner): {unacc_bn}")
    page.locator('#physEyeSeg button[data-eye="hyperopia"]').click()
    hyp_note = page.locator("#physNote").inner_text()
    assert_true("年老" not in hyp_note and "不同於老花" in hyp_note, f"Expected Item #4 Hyperopia distinct from Presbyopia: {hyp_note}")
    page.locator("#btnBioDefClear").click()
    hyp_clr_note = page.locator("#physNote").inner_text()
    hyp_clr_bn = page.locator("#examBanner").inner_text()
    assert_true("看遠清晰" in hyp_clr_note and "看遠清晰" in hyp_clr_bn and "視網膜上" in hyp_clr_bn,
                f"Expected Biology Hyperopia Clear-Far sync: note={hyp_clr_note} | bn={hyp_clr_bn}")
    page.locator('#physEyeSeg button[data-eye="presbyopia"]').click()
    pres_bn = page.locator("#examBanner").inner_text()
    pres_note = page.locator("#physNote").inner_text()
    assert_true("年老遠視" not in pres_bn and "年老遠視" not in pres_note and "非遠視" in pres_bn and "並非遠視" in pres_note,
                f"Expected Item #4 Presbyopia distinct from Hyperopia: {pres_bn} | {pres_note}")
    page.locator("#btnBioDefClear").click()
    pres_clr_note = page.locator("#physNote").inner_text()
    pres_clr_bn = page.locator("#examBanner").inner_text()
    assert_true("看遠清晰" in pres_clr_note and "並非遠視" in pres_clr_note and "看遠清晰" in pres_clr_bn and "視網膜上" in pres_clr_bn,
                f"Expected Biology Presbyopia Clear-Far sync: note={pres_clr_note} | bn={pres_clr_bn}")
    page.locator('#physEyeSeg button[data-eye="myopia"]').click()
    page.locator("#btnBioDefClear").click()
    myo_clr_note = page.locator("#physNote").inner_text()
    myo_clr_bn = page.locator("#examBanner").inner_text()
    assert_true("看近清晰" in myo_clr_note and "看近清晰" in myo_clr_bn and "視網膜上" in myo_clr_bn,
                f"Expected Biology Myopia Clear-Near sync: note={myo_clr_note} | bn={myo_clr_bn}")
    bio_cards_txt = page.evaluate("""() => {
      document.getElementById('btnLabels').click();
      const out = ['cornea', 'lens'].map(id => {
        const ch = Array.from(document.querySelectorAll('#labLayer .labChip')).find(c => c.dataset && c.dataset.id === id || c.innerText.includes(id === 'cornea' ? '角膜' : '晶狀體'));
        ch.click(); return document.getElementById('labCardBody').innerText;
      }).join(' | ');
      document.getElementById('btnLabels').click();
      return out;
    }""")
    assert_true("散光" not in bio_cards_txt and "白內障" not in bio_cards_txt and "老花／遠視" not in bio_cards_txt,
                f"Expected Item #4/#8 cleaned bio organ cards without astigmatism/cataract/old-sight conflation: {bio_cards_txt}")

    # Dual-cause defect toggle & Play Glasses animation in Bio Myopia + Item #3 mode switch reset
    page.locator('#physEyeSeg button[data-eye="myopia"]').click()
    page.wait_for_timeout(120)
    assert_true(page.locator('#bioCauseRow').is_visible() and page.locator('#bioDefectDemoGrp').is_visible() and page.locator('#btnBioGlassPlay').is_visible(),
                "Expected dual-cause & Play Glasses controls in Bio defect mode")
    page.locator('#btnCauseLens').click()
    assert_true(page.evaluate("window.__v2.bioDefectCause") == "lens", "Expected bioDefectCause switch to 'lens'")
    page.locator('#modeTabs button[data-mode="full"]').click()
    page.wait_for_timeout(120)
    reset_from_bio = page.evaluate("({ mode: window.__v2.mode, eye: window.__v2.eye, fl: window.__v2.FL, u: window.__v2.state.m.u_mm, A: window.__v2.state.A, def: window.__v2.state.m.defocus_mm })")
    assert_true(reset_from_bio["mode"] == "full" and reset_from_bio["eye"] == "normal" and reset_from_bio["fl"] == 0 and abs(reset_from_bio["u"] - 250.0) < 0.2 and abs(reset_from_bio["A"] - 4.0) < 0.05 and abs(reset_from_bio["def"]) < 0.05,
                f"Expected Item #3 switching Biology Myopia -> Full resets to sharp normal eye at 250 mm (A=4.0 D): {reset_from_bio}")
    page.locator('#modeTabs button[data-mode="biology"]').click()
    page.locator('#physEyeSeg button[data-eye="myopia"]').click()
    page.wait_for_timeout(120)
    page.locator('#btnBioGlassPlay').click()
    page.wait_for_function("window.__v2.FL < -1.5", timeout=8000)

    # 3-tab PiP Pupil tab + Ishihara Deutan + Independent panel hide/restore
    page.locator('#pipModeSeg button[data-pip="pupil"]').click()
    assert_true(page.evaluate("window.__v2.pipMode") == "pupil" and "虹膜肌" in page.locator('#pipTitleTxt').inner_text(),
                "Expected Pupil PiP tab active")
    page.locator('#pipModeSeg button[data-pip="lens"]').click()
    page.locator('#bioColorWrap summary').click()
    page.locator('#btnBioCvdDeutan').click()
    assert_true("綠" in page.locator('#bioCvdNote').inner_text() or "Deut" in page.locator('#bioCvdNote').inner_text(),
                f"Expected Deutan note in Ishihara 74 card: {page.locator('#bioCvdNote').inner_text()}")
    page.locator('#sidePanelClose').click()
    assert_true(not page.evaluate("window.__v2.sidePanelOn") and page.locator('#btnShowSideFloat').is_visible(), "Expected #sidePanelClose to hide side panel & show restore pill")
    page.locator('#btnShowSideFloat').click()
    page.locator('#stage2dClose').click()
    assert_true(not page.evaluate("window.__v2.stage2dOn") and page.locator('#btnShow2dFloat').is_visible(), "Expected #stage2dClose to hide 2D stage & show restore pill")
    page.locator('#btnShow2dFloat').click()
    assert_true(page.evaluate("window.__v2.sidePanelOn && window.__v2.stage2dOn"), "Expected panels restored cleanly")

    page.locator('#modeTabs button[data-mode="quiz"]').click()
    assert_true(page.locator('#labLayer').is_hidden() and page.locator('#btnLabels').is_hidden() and page.locator("#stage2d").is_hidden() and page.locator("#sidePanel").is_hidden() and page.locator("#quizOverlay").is_visible(),
                "Quiz floating overlay / hide checks failed")
    tgt = page.evaluate("window.__v2.quiz.target")
    page.evaluate("(t) => window.__v2.simulateClick3d(t)", tgt)
    assert_true(page.evaluate("window.__v2.quiz.qScore") == 1 and page.evaluate("window.__v2.quiz.mcCount") == 10 and "1 / 8" in page.locator("#quizScore").inner_text(),
                f"Quiz click3d / 8 score failed: {page.locator('#quizScore').inner_text()}")
    page.locator('#quizTypeSeg button[data-qtype="mc"]').click()
    assert_true(page.locator('#quizOptions button').count() == 4 and page.locator('#quizDots .qDot').count() == 10 and page.locator('#quizLoTag').is_visible(),
                "Quiz MC 2x2 options, LO tag, or 10 dots check failed")
    page.locator('#quizOptions button').nth(0).click()
    page.locator('#quizDots button[data-qidx="9"]').click()
    page.locator('#quizOptions button').nth(1).click()
    page.locator('#btnQuizNext').click()
    assert_true(page.locator('#quizSummary').is_visible() and page.locator('#quizSummary .quizSumItem').count() == 10,
                "Quiz summary completion view failed")
    page.locator('#quizSummary .quizSumItem').nth(0).click()
    assert_true(page.locator('#quizBody').is_visible() and page.evaluate("window.__v2.quiz.qIdx === 0 && window.__v2.quiz.qAnswered"),
                "Quiz summary click-to-review jump failed")
    page.locator('#btnQuizClose').click()
    assert_true(page.evaluate("window.__v2.mode === 'biology'") and page.locator('#quizOverlay').is_hidden(),
                f"Expected #btnQuizClose to restore prior biology mode: {page.evaluate('window.__v2.mode')}")

    page.locator('#modeTabs button[data-mode="full"]').click()
    page.locator('#langSeg button[data-lang="en"]').click()
    assert_true("Concave" in page.locator('#modeTabs button[data-mode="concave"]').inner_text(), "EN lang switch failed")
    en_eye_fit = page.evaluate("""() => Array.from(document.querySelectorAll('#physEyeSeg button')).map(b => ({ t: b.innerText, sw: b.scrollWidth, cw: b.clientWidth }))""")
    assert_true(en_eye_fit[1]["t"] == "Short-sightedness" and en_eye_fit[2]["t"] == "Long-sightedness" and "Presbyopia" in en_eye_fit[3]["t"] and all(x["sw"] <= x["cw"] + 1 for x in en_eye_fit),
                f"Expected EN Short/Long-sightedness & Presbyopia buttons without truncation: {en_eye_fit}")
    assert_true("n=1" in page.locator("#s3ThinBadge").inner_text() and "n′=1.336" in page.locator("#s3ThinBadge").inner_text(), "EN thin badge missing")
    page.locator("#btnLabels").click()
    en_lab_texts = page.evaluate("() => Array.from(document.querySelectorAll('#labLayer .labChip')).filter(c => !c.hidden).map(c => c.innerText.trim())")
    assert_true("Suspensory ligaments" in en_lab_texts and all("Zonul" not in x for x in en_lab_texts),
                f"Expected 'Suspensory ligaments' (no Zonules) in EN 3D labels: {en_lab_texts}")
    page.locator("#btnLabels").click()
    page.evaluate("window.__v2.setU('far'); window.__v2.setA(0);")
    assert_true("Inverted" not in page.locator("#mNat").inner_text() and "Point" in page.locator("#mNat").inner_text(),
                f"EN u=inf nature failed: {page.locator('#mNat').inner_text()}")
    page.locator('#modeTabs button[data-mode="concave"]').click()
    page.locator('#ccvURegimes button[data-reg="inf"]').click()
    assert_true("|v| = |f|" in page.locator("#ccvLiveLine").inner_text() and "Erect" not in page.locator("#cmNat").inner_text(),
                f"EN Concave u=inf parity failed: {page.locator('#ccvLiveLine').inner_text()} | {page.locator('#cmNat').inner_text()}")

    page.locator('#langSeg button[data-lang="zh"]').click()
    page.locator('#modeTabs button[data-mode="full"]').click()
    page.locator('#btnReset').click()
    assert_true(page.evaluate("window.__v2.eye === 'normal' && Math.abs(window.__v2.state.A - 4.0) < 0.05 && Math.abs(window.__v2.state.m.defocus_mm) < 0.05 && !window.__v2.autoAcc && !window.__v2.accAnim.active && window.__v2.accSpeed === 1 && window.__v2.rayDisplayMode === 'object' && !window.__v2.sidePanelOn && window.__v2.lensPipOn && Math.abs(window.__v2.state.m.u_mm - 250.0) < 0.2 && Math.abs(window.__v2.objH - 14.5) < 0.1"), "Reset failed")

    # ?u=36 query param & B2 iPad 1180x820 #stage2d scrollH <= clientH check
    u_page = ctx.new_page()
    u_page.set_viewport_size({"width": 1180, "height": 820})
    u_page.goto(f"{V2_HTTP}?u=36", wait_until="networkidle")
    u_page.wait_for_function("window.__ready === true", timeout=15000)
    assert_true(abs(u_page.evaluate("window.__v2.state.m.u_mm") - 36) < 0.1 and u_page.locator('#uRegimes button[data-reg="2f"]').evaluate("el => el.classList.contains('on')"),
                "Expected ?u=36 to initialize u_mm=36 and highlight 2f regime button")
    ipad_s2 = u_page.evaluate("() => { const s2 = document.getElementById('stage2d'); return { sh: s2.scrollHeight, ch: s2.clientHeight }; }")
    assert_true(ipad_s2["sh"] <= ipad_s2["ch"] + 2, f"Expected B2 #stage2d fits 1180x820 without vertical overflow: {ipad_s2}")
    # Mobile 390x844 touch check: #dock below #modeTabs, #lens2dCanvas visible inside #stage2d
    u_page.set_viewport_size({"width": 390, "height": 844})
    u_page.wait_for_timeout(120)
    mob_fit = u_page.evaluate("""() => {
      const m = document.getElementById('modeTabs').getBoundingClientRect();
      const d = document.getElementById('dock').getBoundingClientRect();
      const s2El = document.getElementById('stage2d');
      const s2 = s2El.getBoundingClientRect();
      const cv = document.getElementById('lens2dCanvas').getBoundingClientRect();
      const fltVis = getComputedStyle(document.getElementById('btnShowSideFloat')).display !== 'none';
      return { modeBot: m.bottom, dockTop: d.top, dockLeft: d.left, s2Bot: s2.bottom, s2Sh: s2El.scrollHeight, s2Ch: s2El.clientHeight, cvBot: cv.bottom, cvH: cv.height, fltVis };
    }""")
    assert_true(mob_fit["dockTop"] >= mob_fit["modeBot"] - 2 and mob_fit["dockLeft"] <= 12 and (not mob_fit["fltVis"]) and mob_fit["cvH"] >= 90 and mob_fit["cvBot"] <= mob_fit["s2Bot"] + 2 and mob_fit["s2Sh"] <= mob_fit["s2Ch"] + 2,
                f"Expected 390x844 clean #dock alignment, hidden float btn, & unclipped #stage2d/#lens2dCanvas: {mob_fit}")

    # URL regression checks: (1) 1180x820 bifocal PiP clearance; (2) ?mode=biology&eye=myopia consistent far-blur state
    u_page.set_viewport_size({"width": 1180, "height": 820})
    u_page.goto(f"{V2_HTTP}?mode=full&eye=presbyopia&pcase=bifocal&corr=1&view=iso&pipmode=view", wait_until="networkidle")
    u_page.wait_for_function("window.__ready === true", timeout=15000)
    u_page.wait_for_timeout(120)
    bf_1180 = u_page.evaluate("window.__v2.getSpecDebug()")
    assert_true(bf_1180["specVirtClearOfPip"], f"Expected 1180x820 bifocal specVirt clear of #lensPip: {bf_1180}")

    u_page.set_viewport_size({"width": 1440, "height": 900})
    u_page.goto(f"{V2_HTTP}?mode=biology&eye=myopia", wait_until="networkidle")
    u_page.wait_for_function("window.__ready === true", timeout=15000)
    u_page.wait_for_timeout(120)
    bio_myo_init = u_page.evaluate("""() => ({
      uInf: !Number.isFinite(window.__v2.state.m.u_mm),
      def: window.__v2.state.m.defocus_mm,
      focusPos: window.__v2.s2Geom?.focusPos,
      blurOn: document.getElementById('btnBioDefBlur').classList.contains('on'),
      clearOn: document.getElementById('btnBioDefClear').classList.contains('on')
    })""")
    assert_true(bio_myo_init["uInf"] and bio_myo_init["def"] < -0.5 and bio_myo_init["focusPos"] == "front" and bio_myo_init["blurOn"] and not bio_myo_init["clearOn"],
                f"Expected consistent far-blur state on ?mode=biology&eye=myopia: {bio_myo_init}")

    # 7. Bilingual 8-Stage Guided 3D Cinema Tour + Stage 5 CVD + Stage 7 Ray Rules + Stage 8 Scale & <f Flip + 16 Audio MP3s
    u_page.goto(V2_HTTP, wait_until="networkidle")
    u_page.wait_for_function("window.__ready === true", timeout=15000)
    assert_true(u_page.locator("#tourOverlay").is_hidden() and "導覽講解" in u_page.locator("#btnTour").inner_text(),
                "Tour should start inactive with '導覽講解' trigger pill")
    u_page.locator("#btnTour").click()
    u_page.wait_for_timeout(120)
    t1 = u_page.evaluate("""() => ({
      t: window.__v2.tour,
      btnCls: document.getElementById('btnTour').className,
      btnTxt: document.getElementById('btnTour').innerText,
      priKw: document.querySelectorAll('#tourSubPrimary .tourKw.pri').length,
      secKw: document.querySelectorAll('#tourSubSecondary .tourKw.sec').length,
      pills: document.querySelectorAll('#tourPills .tourPill').length
    })""")
    assert_true(t1["t"]["active"] and t1["t"]["stageCount"] == 8 and t1["t"]["stageIndex"] == 0 and t1["t"]["tourFxActive"] and "on" in t1["btnCls"] and "導覽中" in t1["btnTxt"] and t1["priKw"] >= 3 and t1["secKw"] >= 2 and t1["pills"] == 8,
                f"Expected active bilingual Stage 1 tour overlay (8 stages + 3D FX): {t1}")

    audio_checks = u_page.evaluate("""async () => {
      const files = ['01-overview.mp3','02-cornea.mp3','03-accommodation.mp3','04-pupilReflex.mp3','05-retinaColor.mp3','06-defects.mp3','07-rayRules.mp3','08-magnifyFlip.mp3'];
      const res = [];
      for (const l of ['tour_zh', 'tour_en']) {
        for (const f of files) {
          const r = await fetch('audio/' + l + '/' + f, { method: 'HEAD' });
          res.push({ path: l + '/' + f, status: r.status, len: Number(r.headers.get('content-length') || 0) });
        }
      }
      return res;
    }""")
    assert_true(len(audio_checks) == 16 and all(a["status"] == 200 and a["len"] > 50000 for a in audio_checks),
                f"Expected all 16 tour MP3s served HTTP 200 (>50KB): {audio_checks}")
    # Pause auto-advance for deterministic interactive stage & shortcut checks, then resume before Escape
    u_page.locator("#tourPlay").click()
    assert_true(not u_page.evaluate("window.__v2.tour.playing"), "Expected #tourPlay click to pause tour")
    u_page.locator('#tourPills button[data-tidx="0"]').click()
    u_page.wait_for_timeout(100)

    # Stage 1 Option 1: ~1.8s full-label peek -> auto-hide -> sequential Organ Spotlight relay
    u_page.evaluate("window.__v2.setTourProgress(0.05)")
    assert_true(u_page.evaluate("window.__v2.labelsOn && window.__v2.tour.spotlightIds.length === 0"), "Expected Stage 1 p=0.05 to keep full overview labels")
    u_page.evaluate("window.__v2.setTourProgress(0.20)")
    assert_true(u_page.evaluate("!window.__v2.labelsOn && window.__v2.tour.spotlightIds[0] === 'cornea'") and not u_page.locator("#tourSpotLayer").is_hidden(),
                f"Expected Stage 1 p=0.20 to fade overview labels and spotlight cornea: {u_page.evaluate('window.__v2.tour')}")
    u_page.evaluate("window.__v2.setTourProgress(0.50)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'lens'"), "Expected Stage 1 p=0.50 lens spotlight")
    u_page.evaluate("window.__v2.setTourProgress(0.80)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'retina'"), "Expected Stage 1 p=0.80 retina spotlight")

    # Jump Stage 2 (Cornea double-refraction FX, Δn badges, 2-Act lens sync & Underwater demo)
    u_page.locator('#tourPills button[data-tidx="1"]').click()
    u_page.wait_for_timeout(120)
    u_page.evaluate("window.__v2.setTourProgress(0.25)")
    u_page.wait_for_timeout(100)
    s2_act1 = u_page.evaluate("""() => ({
      idx: window.__v2.tour.stageIndex,
      ratioVis: document.querySelectorAll('#tourActions .tourRatioBar .tourRatioSeg').length === 2,
      badges: Array.from(document.querySelectorAll('#optLabLayer .optTag')).filter(el => !el.hidden && el.innerText.includes('Δn=')).map(el => el.innerText)
    })""")
    assert_true(s2_act1["idx"] == 1 and s2_act1["ratioVis"] and len(s2_act1["badges"]) == 2,
                f"Stage 2 Act 1 ratio bar & 2 Δn badges failed: {s2_act1}")
    u_page.evaluate("window.__v2.setTourProgress(0.85)")
    assert_true(u_page.evaluate("window.__v2.state.A > 2.0 && Math.abs(window.__v2.state.m.u_mm - 250) < 1"),
                "Stage 2 Act 2 lens fine-tune sync failed")
    u_page.locator('#tourActions button[data-tact="cornea-water"]').click()
    assert_true(u_page.evaluate("window.__v2.underwaterOn && window.__v2.state.m.defocus_mm > 25"),
                "Stage 2 Underwater n=1.33 simulation failed")

    # Jump Stage 3 (Accommodation + Lens PiP) & Stage 4 (Front Pupil Reflex)
    u_page.locator('#tourPills button[data-tidx="2"]').click()
    u_page.wait_for_timeout(120)
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 2 && !window.__v2.underwaterOn && window.__v2.lensPipOn && window.__v2.pipMode === 'lens'"), "Stage 3 or underwaterOn reset failed")
    u_page.evaluate("window.__v2.setTourProgress(0.15)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'ciliary'"), "Expected Stage 3 p=0.15 ciliary spotlight")
    u_page.evaluate("window.__v2.setTourProgress(0.38)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'zonules'"), "Expected Stage 3 p=0.38 zonules spotlight")
    u_page.evaluate("window.__v2.setTourProgress(0.62)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'lens'"), "Expected Stage 3 p=0.62 lens spotlight")
    u_page.locator('#tourPills button[data-tidx="3"]').click()
    u_page.wait_for_timeout(120)
    u_page.evaluate("window.__v2.setTourProgress(0.25)")
    assert_true(u_page.evaluate("JSON.stringify(window.__v2.tour.spotlightIds) === JSON.stringify(['iris_circular','pupil'])"),
                f"Expected Stage 4 bright dual spotlight: {u_page.evaluate('window.__v2.tour.spotlightIds')}")
    u_page.locator('#tourActions button[data-tact="pupil-dim"]').click()
    u_page.wait_for_function("window.__v2.pupilMm >= 5.5", timeout=6000)
    assert_true(u_page.evaluate("JSON.stringify(window.__v2.tour.spotlightIds) === JSON.stringify(['iris_radial','pupil'])"),
                f"Expected Stage 4 dim dual spotlight: {u_page.evaluate('window.__v2.tour.spotlightIds')}")
    bp_z = u_page.evaluate("""() => {
      const T = window.THREE; let maxZ = -1e9, p = null;
      window.__app.scene.traverse((o) => { if (o.isMesh && o.name === 'Pupil_Backplate') p = o; });
      if (!p) return null;
      p.updateWorldMatrix(true, false);
      const pos = p.geometry.attributes.position, v = new T.Vector3();
      for (let i = 0; i < pos.count; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(p.matrixWorld); if (v.z > maxZ) maxZ = v.z; }
      return +maxZ.toFixed(2);
    }""")
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 3 && window.__v2.pipMode === 'pupil' && window.__v2.pupilMm >= 5.5") and (bp_z is not None and bp_z < 9.0),
                f"Stage 4 dim pupil or Pupil_Backplate Z behind iris failed: bp_z={bp_z}")

    # Test Draggable 8-Chapter Timeline Scrubber (#tourProgWrap / #tourProgTrack)
    tl_chk = u_page.evaluate("""() => ({
      ticks: document.querySelectorAll('#tourProgTicks .tourTick').length,
      time: document.getElementById('tourTimeLbl')?.innerText || ''
    })""")
    assert_true(tl_chk["ticks"] == 7 and "/" in tl_chk["time"], f"Expected 7 chapter ticks and time label: {tl_chk}")
    trk_box = u_page.locator("#tourProgTrack").bounding_box()
    u_page.mouse.click(trk_box["x"] + trk_box["width"] * 0.62, trk_box["y"] + trk_box["height"] / 2)
    u_page.wait_for_timeout(100)
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 5") and u_page.evaluate("parseFloat(document.getElementById('tourProgFill').style.width) > 55") and u_page.evaluate("!document.getElementById('tourOverlay').style.getPropertyValue('--tx') || parseFloat(document.getElementById('tourOverlay').style.getPropertyValue('--tx')) === 0"),
                f"Expected clicking 62% on timeline scrubber to jump into Stage 6 without dragging card: stage={u_page.evaluate('window.__v2.tour.stageIndex')}")
    trk_box2 = u_page.locator("#tourProgTrack").bounding_box()
    u_page.mouse.click(trk_box2["x"] + trk_box2["width"] * 0.28, trk_box2["y"] + trk_box2["height"] / 2)
    u_page.wait_for_timeout(100)
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 2 && window.__v2.state.A > 0.3"),
                "Expected clicking 28% on timeline scrubber to jump into Stage 3 with synchronized accommodation A > 0.3")

    # Playing scrubber drag/click across chapters must switch audioActualSrc & audioStageIdx (never replay old stage MP3)
    u_page.locator('#tourPills button[data-tidx="0"]').click()
    u_page.locator("#tourPlay").click()
    u_page.wait_for_timeout(120)
    assert_true(u_page.evaluate("window.__v2.tour.playing && window.__v2.tour.audioStageIdx === 0 && (window.__v2.tour.audioActualSrc || '').includes('01-overview.mp3')"),
                f"Expected Stage 1 active audio before scrub: {u_page.evaluate('window.__v2.tour')}")
    tb_play = u_page.locator("#tourProgTrack").bounding_box()
    u_page.mouse.move(tb_play["x"] + tb_play["width"] * 0.05, tb_play["y"] + tb_play["height"] / 2)
    u_page.mouse.down()
    u_page.mouse.move(tb_play["x"] + tb_play["width"] * 0.60, tb_play["y"] + tb_play["height"] / 2, steps=6)
    u_page.mouse.up()
    u_page.wait_for_timeout(180)
    scrub6 = u_page.evaluate("window.__v2.tour")
    assert_true(scrub6["stageIndex"] == 5 and scrub6["audioStageIdx"] == 5 and "06-defects.mp3" in (scrub6["audioActualSrc"] or ""),
                f"Expected dragging timeline to 60% to switch audio from 01-overview to 06-defects: {scrub6}")

    u_page.locator('#tourPills button[data-tidx="6"]').click()
    u_page.wait_for_timeout(120)
    assert_true(u_page.evaluate("window.__v2.tour.audioStageIdx === 6 && (window.__v2.tour.audioActualSrc || '').includes('07-rayRules.mp3')"),
                f"Expected Stage 7 pill to play 07-rayRules.mp3: {u_page.evaluate('window.__v2.tour')}")
    tb_play2 = u_page.locator("#tourProgTrack").bounding_box()
    u_page.mouse.click(tb_play2["x"] + tb_play2["width"] * 0.36, tb_play2["y"] + tb_play2["height"] / 2)
    u_page.wait_for_timeout(180)
    scrub4 = u_page.evaluate("window.__v2.tour")
    assert_true(scrub4["stageIndex"] == 3 and scrub4["audioStageIdx"] == 3 and "04-pupilReflex.mp3" in (scrub4["audioActualSrc"] or ""),
                f"Expected clicking 36% from Stage 7 to switch audio to 04-pupilReflex.mp3: {scrub4}")

    u_page.locator('#langSeg button[data-lang="en"]').click()
    u_page.wait_for_timeout(120)
    tb_en = u_page.locator("#tourProgTrack").bounding_box()
    u_page.mouse.click(tb_en["x"] + tb_en["width"] * 0.28, tb_en["y"] + tb_en["height"] / 2)
    u_page.wait_for_timeout(180)
    scrub3_en = u_page.evaluate("window.__v2.tour")
    assert_true(scrub3_en["stageIndex"] == 2 and scrub3_en["audioStageIdx"] == 2 and "tour_en/03-accommodation.mp3" in (scrub3_en["audioActualSrc"] or ""),
                f"Expected EN scrubber jump to 28% to play tour_en/03-accommodation.mp3: {scrub3_en}")

    u_page.locator('#langSeg button[data-lang="zh"]').click()
    u_page.locator("#tourPlay").click()
    u_page.wait_for_timeout(100)
    # Re-restore Stage 4 before continuing Stage 5 next check
    u_page.locator('#tourPills button[data-tidx="3"]').click()
    u_page.wait_for_timeout(100)

    # Stage 5: Retina, Yellow Spot & Red-Green Colour Blindness Shortcuts
    u_page.locator('#tourPills button[data-tidx="4"]').click()
    u_page.wait_for_timeout(120)
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 4 && !window.__v2.labelsOn && window.__v2.pipMode === 'view' && window.__v2.tour.spotlightIds[0] === 'fovea'") and not u_page.locator("#tourCvdPlate").is_hidden(),
                "Expected Stage 5 clutter-free view PiP, fovea spotlight & #tourCvdPlate Ishihara canvas")
    u_page.evaluate("window.__v2.setTourProgress(0.42)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'blindspot'"), "Expected Stage 5 p=0.42 blindspot spotlight")
    u_page.locator('#tourActions button[data-tact="cvd-protan"]').click()
    assert_true(u_page.evaluate("window.__v2.bioCvdMode === 'protanopia'") and "紅色盲" in u_page.locator(".tourActStatus").inner_text(),
                "Expected Protanopia shortcut to switch bioCvdMode live")
    u_page.locator('#tourActions button[data-tact="cvd-deutan"]').click()
    assert_true(u_page.evaluate("window.__v2.bioCvdMode === 'deuteranopia'") and "綠色盲" in u_page.locator(".tourActStatus").inner_text(),
                "Expected Deuteranopia shortcut to switch bioCvdMode live")

    # Stage 6: Defects 3-Act Choreography (Myopia -> Hyperopia -> Bifocal 3/4) + Top-docked clearance over #stage2d
    u_page.locator('#tourNext').click()
    u_page.wait_for_timeout(120)
    ov6 = u_page.evaluate("""() => {
      const ov = document.getElementById('tourOverlay').getBoundingClientRect();
      const s2 = document.getElementById('stage2d').getBoundingClientRect();
      const st = document.querySelector('#tourActions .tourActStatus');
      return { idx: window.__v2.tour.stageIndex, topDock: document.getElementById('tourOverlay').classList.contains('top-dock'), ovBot: ov.bottom, s2Top: s2.top, statusVis: !!st && st.offsetHeight > 0 };
    }""")
    assert_true(ov6["idx"] == 5 and ov6["topDock"] and ov6["ovBot"] <= ov6["s2Top"] + 4 and ov6["statusVis"],
                f"Expected Stage 6 top-docked clear of #stage2d with status pill: {ov6}")

    # Verify Stage 6 3-Act Choreo progression via setTourProgress
    u_page.evaluate("window.__v2.setTourProgress(0.05)")
    assert_true(u_page.evaluate("window.__v2.eye === 'myopia' && Math.abs(window.__v2.FL) < 0.05 && window.__v2.state.m.defocus_mm < -0.5"),
                "Stage 6 Act 1 blur (myopia) failed")
    u_page.evaluate("window.__v2.setTourProgress(0.20)")
    assert_true(u_page.evaluate("window.__v2.eye === 'myopia' && window.__v2.glassAnim.active && window.__v2.glassAnim.targetFL < -1.0"),
                "Stage 6 Act 1 concave glass slide-in trigger failed")
    u_page.evaluate("window.__v2.setTourProgress(0.38)")
    assert_true(u_page.evaluate("window.__v2.eye === 'hyperopia' && Math.abs(window.__v2.FL) < 0.05 && window.__v2.state.m.defocus_mm > 0.5"),
                "Stage 6 Act 2 blur (hyperopia behind retina) failed")
    u_page.evaluate("window.__v2.setTourProgress(0.52)")
    assert_true(u_page.evaluate("window.__v2.eye === 'hyperopia' && window.__v2.glassAnim.active && window.__v2.glassAnim.targetFL > 1.0"),
                "Stage 6 Act 2 convex glass slide-in trigger failed")
    u_page.evaluate("window.__v2.setTourProgress(0.74)")
    assert_true(u_page.evaluate("window.__v2.eye === 'presbyopia' && window.__v2.bifocalOn && !Number.isFinite(window.__v2.state.m.u_mm) && Math.abs(window.__v2.state.m.defocus_mm) < 0.15 && window.__v2.camAz < 1.25"),
                "Stage 6 Act 3 bifocal far (upper concave + 3/4 oblique cam) failed")
    u_page.evaluate("window.__v2.setTourProgress(0.90)")
    assert_true(u_page.evaluate("window.__v2.eye === 'presbyopia' && window.__v2.bifocalOn && Math.abs(window.__v2.state.m.u_mm - 250) < 1 && Math.abs(window.__v2.state.m.defocus_mm) < 0.15"),
                "Stage 6 Act 3 bifocal near (lower convex) failed")

    # Verify Stage 6 inline shortcuts
    u_page.locator('#tourActions button[data-tact="def-presby"]').click()
    assert_true(u_page.evaluate("window.__v2.eye === 'presbyopia' && window.__v2.presbyCase === 'only' && window.__v2.FL > 1.0 && Math.abs(window.__v2.state.m.defocus_mm) < 0.15"),
                "Stage 6 def-presby shortcut failed")
    u_page.locator('#tourActions button[data-tact="def-hyper"]').click()
    assert_true(u_page.evaluate("window.__v2.eye === 'hyperopia' && window.__v2.FL > 1.0 && Math.abs(window.__v2.state.m.defocus_mm) < 0.15"),
                "Stage 6 def-hyper shortcut failed")
    u_page.locator('#tourActions button[data-tact="def-bifocal"]').click()
    assert_true(u_page.evaluate("window.__v2.eye === 'presbyopia' && window.__v2.bifocalOn && Math.abs(window.__v2.state.m.u_mm - 250) < 1"),
                "Stage 6 def-bifocal first click failed")
    u_page.locator('#tourActions button[data-tact="def-bifocal"]').click()
    assert_true(u_page.evaluate("window.__v2.eye === 'presbyopia' && window.__v2.bifocalOn && !Number.isFinite(window.__v2.state.m.u_mm)"),
                "Stage 6 def-bifocal second click Far toggle failed")

    u_page.evaluate("window.__v2.setTourProgress(0.22)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'spectacle'"), "Expected Stage 6 p=0.22 spectacle spotlight")
    u_page.evaluate("window.__v2.setTourProgress(0.92)")
    assert_true(u_page.evaluate("window.__v2.tour.spotlightIds[0] === 'spectacle'"), "Expected Stage 6 p=0.92 bifocal spectacle spotlight")

    # Verify Stage 6->7 auto-advance clears bifocal/glasses and enters clean bare-eye Stage 7 (u=2f=36mm, thin-lens object rays)
    u_page.evaluate("window.__v2.setTourProgress(0.90); window.__v2.triggerTourAutoAdvance();")
    u_page.wait_for_function("window.__v2.tour.stageIndex === 6", timeout=4000)
    u_page.wait_for_timeout(120)
    u_page.evaluate("if (window.__v2.tour.playing) window.__v2.toggleTourPlay()")
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 6 && window.__v2.eye === 'normal' && !window.__v2.bifocalOn && Math.abs(window.__v2.FL) < 0.01 && window.__v2.s2ViewMode === 'lens' && window.__v2.rayDisplayMode === 'object' && Math.abs(window.__v2.state.m.u_mm - 36.0) < 0.2"),
                "Stage 6->7 auto-advance leaked Stage 6 bifocal state into Stage 7")

    # Stage 7: Principal Ray Rules 1, 2, 3 audio-synced choreo + interactive toggles
    u_page.locator('#tourPills button[data-tidx="6"]').click()
    u_page.wait_for_timeout(120)
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 6"), "Expected jump to Stage 7 rayRules")
    u_page.evaluate("window.__v2.setTourProgress(0.20)")
    assert_true(u_page.evaluate("window.__v2.rayGroups.pRay1Vis && !window.__v2.rayGroups.pRay2Vis && !window.__v2.rayGroups.pRay3Vis && window.__v2.tour.spotlightIds[0] === 'fp' && window.__v2.eyeGhostOn") and "Rule 1" in u_page.locator("#tourActions .tourActStatus").inner_text(),
                "Stage 7 Rule 1 + F' spotlight + ghost eyeball failed")
    u_page.evaluate("window.__v2.setTourProgress(0.50)")
    assert_true(u_page.evaluate("window.__v2.rayGroups.pRay1Vis && window.__v2.rayGroups.pRay2Vis && !window.__v2.rayGroups.pRay3Vis && window.__v2.tour.spotlightIds[0] === 'nodal' && window.__v2.eyeGhostOn") and "Rule 2" in u_page.locator("#tourActions .tourActStatus").inner_text(),
                "Stage 7 Rule 2 + O/N spotlight + ghost eyeball failed")
    u_page.evaluate("window.__v2.setTourProgress(0.75)")
    assert_true(u_page.evaluate("window.__v2.rayGroups.pRay1Vis && window.__v2.rayGroups.pRay2Vis && window.__v2.rayGroups.pRay3Vis && window.__v2.tour.spotlightIds[0] === 'f_obj' && window.__v2.eyeGhostOn") and "Rule 3" in u_page.locator("#tourActions .tourActStatus").inner_text(),
                "Stage 7 Rule 3 + F spotlight + ghost eyeball failed")
    u_page.evaluate("window.__v2.setTourProgress(0.94)")
    assert_true(u_page.evaluate("window.__v2.rayGroups.pRay1Vis && window.__v2.rayGroups.pRay2Vis && window.__v2.rayGroups.pRay3Vis && window.__v2.tour.spotlightIds[0] === 'img_pt' && !window.__v2.eyeGhostOn") and "交會" in u_page.locator("#tourActions .tourActStatus").inner_text(),
                "Stage 7 all-rays convergence + full-eye review failed")
    u_page.locator('#tourActions button[data-tact="rule-ghost"]').click()
    assert_true(u_page.evaluate("window.__v2.eyeGhostOn"), "Expected rule-ghost toggle to turn Ghost Eye ON")
    u_page.locator('#tourActions button[data-tact="rule-1"]').click()
    r1_vis = u_page.evaluate("({ r1: window.__v2.rayGroups.pRay1Vis, r2: window.__v2.rayGroups.pRay2Vis, r3: window.__v2.rayGroups.pRay3Vis, ghost: window.__v2.eyeGhostOn })")
    assert_true(r1_vis["r1"] and not r1_vis["r2"] and not r1_vis["r3"] and r1_vis["ghost"], f"Expected Stage 7 Rule 1 solo + ghost: {r1_vis}")
    u_page.locator('#tourActions button[data-tact="rule-2"]').click()
    r2_vis = u_page.evaluate("({ r1: window.__v2.rayGroups.pRay1Vis, r2: window.__v2.rayGroups.pRay2Vis, r3: window.__v2.rayGroups.pRay3Vis, ghost: window.__v2.eyeGhostOn })")
    assert_true((not r2_vis["r1"]) and r2_vis["r2"] and not r2_vis["r3"] and r2_vis["ghost"], f"Expected Stage 7 Rule 2 solo + ghost: {r2_vis}")
    u_page.locator('#tourActions button[data-tact="rule-3"]').click()
    r3_vis = u_page.evaluate("({ r1: window.__v2.rayGroups.pRay1Vis, r2: window.__v2.rayGroups.pRay2Vis, r3: window.__v2.rayGroups.pRay3Vis, ghost: window.__v2.eyeGhostOn })")
    assert_true((not r3_vis["r1"]) and (not r3_vis["r2"]) and r3_vis["r3"] and r3_vis["ghost"], f"Expected Stage 7 Rule 3 solo + ghost: {r3_vis}")
    u_page.locator('#tourActions button[data-tact="rule-all"]').click()
    rall_vis = u_page.evaluate("({ r1: window.__v2.rayGroups.pRay1Vis, r2: window.__v2.rayGroups.pRay2Vis, r3: window.__v2.rayGroups.pRay3Vis, ghost: window.__v2.eyeGhostOn })")
    assert_true(rall_vis["r1"] and rall_vis["r2"] and rall_vis["r3"] and not rall_vis["ghost"], f"Expected Stage 7 All 3 rays visible + full eyeball: {rall_vis}")

    # Stage 8: Scaling (inf -> >2f -> 2f -> f-2f) & <f 4-Property Flip + Live EN switch + Esc restore
    u_page.locator('#tourPills button[data-tidx="7"]').click()
    u_page.wait_for_timeout(120)
    u_page.locator('#tourActions button[data-tact="mag-gt2f"]').click()
    assert_true(u_page.evaluate("window.__v2.state.m.imaging.mag < 0.95 && window.__v2.state.m.imaging.nature === 'real'"), "Expected >2f diminished real")
    u_page.locator('#tourActions button[data-tact="mag-2f"]').click()
    assert_true(u_page.evaluate("Math.abs(window.__v2.state.m.imaging.mag - 1.0) < 0.05 && window.__v2.state.m.imaging.nature === 'real'"), "Expected 2f same-size real")
    u_page.locator('#tourActions button[data-tact="mag-f2f"]').click()
    assert_true(u_page.evaluate("window.__v2.state.m.imaging.mag > 1.5 && window.__v2.state.m.imaging.nature === 'real'"), "Expected f-2f magnified real")
    u_page.locator('#tourActions button[data-tact="mag-ltf"]').click()
    assert_true(u_page.evaluate("window.__v2.state.m.imaging.nature === 'virtual' && window.__v2.state.m.imaging.mag > 1.5") and
                u_page.locator(".tourActStatus.flip").is_visible() and "反轉" in u_page.locator(".tourActStatus.flip").inner_text(),
                "Expected <f 4-property flip virtual magnified banner")

    u_page.locator('#langSeg button[data-lang="en"]').click()
    u_page.wait_for_timeout(80)
    en_mid = u_page.evaluate("""() => ({
      idx: window.__v2.tour.stageIndex,
      active: window.__v2.tour.active,
      audioSrc: window.__v2.tour.audioSrc,
      btnTxt: document.getElementById('btnTour').innerText,
      vTxt: document.getElementById('tourVoiceBtn').innerText,
      title: document.getElementById('tourTitle').innerText,
      flipTxt: document.querySelector('.tourActStatus.flip')?.innerText || ''
    })""")
    assert_true(en_mid["active"] and en_mid["idx"] == 7 and "08-magnifyFlip.mp3" in en_mid["audioSrc"] and "Tour On" in en_mid["btnTxt"] and "EN Voice" in en_mid["vTxt"] and "Flip" in en_mid["title"] and "FLIP:" in en_mid["flipTxt"],
                f"Expected live ZH->EN Stage 8 translation without resetting stage: {en_mid}")
    u_page.locator('#tourBilingualBtn').click()
    assert_true(u_page.locator("#tourSubSecondary").is_hidden(), "Expected #tourBilingualBtn to hide secondary subtitle")
    u_page.locator('#tourBilingualBtn').click()
    assert_true(not u_page.locator("#tourSubSecondary").is_hidden(), "Expected #tourBilingualBtn to restore secondary subtitle")
    u_page.locator('#langSeg button[data-lang="zh"]').click()
    u_page.locator("#tourPlay").click()
    assert_true(u_page.evaluate("window.__v2.tour.playing"), "Expected second #tourPlay click to resume tour")

    # Stage 8 end must stop cleanly (no auto-loop back to Stage 1) in both ZH and EN; Replay restarts at Stage 1
    u_page.evaluate("window.__v2.triggerTourAutoAdvance()")
    u_page.wait_for_timeout(180)
    zh_end = u_page.evaluate("({ active: window.__v2.tour.active, idx: window.__v2.tour.stageIndex, playing: window.__v2.tour.playing, progress: window.__v2.tour.progress, playTxt: document.getElementById('tourPlay').innerText })")
    assert_true(zh_end["active"] and zh_end["idx"] == 7 and (not zh_end["playing"]) and zh_end["progress"] >= 0.99 and "重播" in zh_end["playTxt"],
                f"Expected ZH Stage 8 completion to stop cleanly without looping: {zh_end}")
    u_page.locator('#langSeg button[data-lang="en"]').click()
    u_page.wait_for_timeout(80)
    assert_true("Replay" in u_page.locator("#tourPlay").inner_text(), f"Expected EN Replay label: {u_page.locator('#tourPlay').inner_text()}")
    u_page.evaluate("window.__v2.triggerTourAutoAdvance()")
    u_page.wait_for_timeout(180)
    en_end = u_page.evaluate("({ active: window.__v2.tour.active, idx: window.__v2.tour.stageIndex, playing: window.__v2.tour.playing, playTxt: document.getElementById('tourPlay').innerText })")
    assert_true(en_end["active"] and en_end["idx"] == 7 and (not en_end["playing"]) and "Replay" in en_end["playTxt"],
                f"Expected EN Stage 8 completion to stop cleanly without looping: {en_end}")
    u_page.locator('#langSeg button[data-lang="zh"]').click()
    u_page.locator("#tourPlay").click()
    u_page.wait_for_timeout(120)
    assert_true(u_page.evaluate("window.__v2.tour.stageIndex === 0 && window.__v2.tour.playing"), "Expected clicking Replay after Stage 8 end to restart at Stage 1")

    u_page.keyboard.press("Escape")
    u_page.wait_for_timeout(120)
    restored = u_page.evaluate("({ active: window.__v2.tour.active, fx: window.__v2.tour.tourFxActive, u: window.__v2.state.m.u_mm, A: window.__v2.state.A, ho: window.__v2.objH, zoom: window.__v2.s2Zoom, split: window.__v2.s2SplitFrac, eye: window.__v2.eye, side: window.__v2.sidePanelOn })")
    assert_true((not restored["active"]) and (not restored["fx"]) and restored["eye"] == "normal" and abs(restored["u"] - 250.0) < 0.2 and abs(restored["A"] - 4.0) < 0.05 and abs(restored["ho"] - 14.5) < 0.1 and abs(restored["zoom"] - 1.0) < 0.02 and (not restored["side"]),
                f"Expected Esc exit to restore pre-tour sharp 25cm state + zoom/h0: {restored}")
    u_page.close()

    # Option 2: 3D Anatomy mode (16-part Inspector, 3-stage Explode, X-Ray, Dynamic Labels, Hide/Isolate, Clean Reset)
    a_page = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2).new_page()
    a_errs = []
    a_page.on("pageerror", lambda err: a_errs.append(f"anat pageerror: {err}"))
    a_page.on("console", lambda msg: a_errs.append(f"anat.{msg.type}: {msg.text}") if msg.type == "error" else None)
    a_page.goto(V2_HTTP, wait_until="networkidle")
    a_page.wait_for_function("window.__ready === true", timeout=20000)
    a_page.locator('#modeTabs button[data-mode="anatomy"]').click()
    a_page.wait_for_timeout(120)
    a0 = a_page.evaluate("""() => ({
      mode: window.__v2.mode,
      anat: window.__v2.anatomy,
      rows: document.querySelectorAll('#anatPartList .anatRow').length,
      dbg: window.__v2.getAnatDebug(),
      dockVis: !document.getElementById('anatDockBar').hidden,
      stage2dOpen: window.__v2.stage2dOpen,
      sp: { sh: document.getElementById('sidePanel').scrollHeight, ch: document.getElementById('sidePanel').clientHeight },
    })""")
    assert_true(a0["mode"] == "anatomy" and a0["rows"] == 16 and a0["dockVis"] and (not a0["stage2dOpen"]) and
                (not a0["dbg"]["raysVis"]) and a0["sp"]["sh"] <= a0["sp"]["ch"] + 2,
                f"Expected clean 3D Anatomy mode entry (16 rows, dock bar, no stage2d/rays, no panel overflow): {a0}")
    a_page.locator('#anatFilterSeg button[data-afilter="both"]').click()
    assert_true(a_page.locator('#anatPartList .anatRow').count() == 8, "Expected 8 cross-topic parts under 'both' filter")
    assert_true(a_page.evaluate("Array.from(document.querySelectorAll('#anatViewSeg button')).every(b => b.scrollWidth <= b.clientWidth + 1)"),
                "Expected #anatViewSeg buttons (including X-Ray) not to truncate")
    a_page.locator('#anatFilterSeg button[data-afilter="all"]').click()
    assert_true(a_page.locator('#anatPartList .anatRow').count() == 16, "Expected all 16 parts restored under 'all' filter")

    # Test 3-stage explode + Fovea/Vessels stay glued to Retina + rays paused
    a_page.evaluate("window.__v2.setExplode(0.65)")
    a_page.wait_for_timeout(100)
    d_exp = a_page.evaluate("window.__v2.getAnatDebug()")
    assert_true(d_exp["corneaZ"] > d_exp["lensZ"] > d_exp["retinaZ"] > d_exp["scleraZ"] > d_exp["nerveZ"] and
                abs(d_exp["foveaZ"] - d_exp["retinaZ"]) < 0.05 and abs(d_exp["vesselsZ"] - d_exp["retinaZ"]) < 0.05 and
                d_exp["corneaZ"] > a0["dbg"]["corneaZ"] + 10.0 and d_exp["scleraZ"] < a0["dbg"]["scleraZ"] - 5.0 and
                d_exp["corneaLabelX"] != a0["dbg"]["corneaLabelX"] and not d_exp["raysVis"],
                f"Expected 3-stage exploded axial order, fovea/vessels glued to retina, dynamic label move & rays paused: {a0['dbg']} -> {d_exp}")

    # Test X-Ray translucency on outer shell + crisp lens + full material restore on Cutaway
    a_page.locator('#anatViewSeg button[data-aview="xray"]').click()
    a_page.wait_for_timeout(80)
    d_xr = a_page.evaluate("window.__v2.getAnatDebug()")
    assert_true(d_xr["scleraOpacity"] <= 0.16 and d_xr["scleraColor"] == "67e8f9" and d_xr["lensOpacity"] >= 0.70,
                f"Expected X-Ray cyan translucent outer shell and opaque lens: {d_xr}")
    a_page.locator('#anatViewSeg button[data-aview="cutaway"]').click()
    a_page.wait_for_timeout(80)
    d_cut = a_page.evaluate("window.__v2.getAnatDebug()")
    assert_true(d_cut["scleraOpacity"] == a0["dbg"]["scleraOpacity"] and d_cut["scleraColor"] == a0["dbg"]["scleraColor"],
                f"Expected Cutaway to restore exact original sclera opacity/color after X-Ray: {a0['dbg']} -> {d_cut}")

    # Test hide button & Isolate part (Lens), then Reset visibility & exit back to Full
    a_page.locator('#anatPartList button[data-aeye="sclera"]').click()
    a_page.wait_for_timeout(60)
    assert_true(a_page.evaluate("window.__v2.getAnatDebug().scleraVis === false"), "Expected eye button to hide Sclera")
    a_page.locator('#anatPartList .anatRow[data-apart="lens"]').click()
    a_page.wait_for_timeout(80)
    assert_true(not a_page.locator('#anatDetailBox').is_hidden(), "Expected #anatDetailBox open after clicking Lens")
    a_page.locator('#btnAnatIsolate').click()
    a_page.wait_for_timeout(80)
    d_iso = a_page.evaluate("window.__v2.getAnatDebug()")
    assert_true(d_iso["lensVis"] is True and d_iso["scleraVis"] is False, f"Expected Lens isolated: {d_iso}")
    a_page.locator('#btnAnatResetVis').click()
    a_page.wait_for_timeout(80)
    assert_true(a_page.evaluate("window.__v2.getAnatDebug().scleraVis === true && window.__v2.anatomy.anatIsolatedPart === null"),
                "Expected Reset Visibility to restore Sclera and clear isolation")
    a_page.locator('#modeTabs button[data-mode="full"]').click()
    a_page.wait_for_timeout(120)
    full_rest = a_page.evaluate("({ mode: window.__v2.mode, exp: window.__v2.anatomy.explodeAmount, def: window.__v2.state.m.defocus_mm, dbg: window.__v2.getAnatDebug() })")
    assert_true(full_rest["mode"] == "full" and full_rest["exp"] == 0 and abs(full_rest["def"]) < 0.05 and full_rest["dbg"]["raysVis"],
                f"Expected leaving Anatomy to reset explode=0 and restore sharp Full Mode optics: {full_rest}")
    a_page.close()

    file_page = ctx.new_page()
    file_errs = []
    file_page.on("pageerror", lambda err: file_errs.append(f"file pageerror: {err}"))
    file_page.goto(V2_FILE, wait_until="domcontentloaded")
    file_page.wait_for_function("window.__ready === true", timeout=15000)
    f_mode = file_page.evaluate("window.__v2.modelMode")
    assert_true(f_mode == "simple", f"Expected procedural fallback over file://, got {f_mode}")
    file_page.close()

    # Mobile Cinema Tour checks (390x580 embedded phone viewport)
    mob_ctx = browser.new_context(viewport={"width": 390, "height": 580}, device_scale_factor=2)
    mob_page = mob_ctx.new_page()
    mob_errs = []
    mob_page.on("pageerror", lambda err: mob_errs.append(f"mob pageerror: {err}"))
    mob_page.on("console", lambda msg: mob_errs.append(f"mob.{msg.type}: {msg.text}") if msg.type == "error" else None)
    mob_page.goto(f"{V2_HTTP}?tour=1", wait_until="networkidle")
    mob_page.wait_for_function("window.__ready === true", timeout=20000)
    mob_s1 = mob_page.evaluate("""() => {
      const ov = document.getElementById('tourOverlay').getBoundingClientRect();
      const topBar = getComputedStyle(document.getElementById('topBar')).display;
      const dock = getComputedStyle(document.getElementById('dock')).display;
      const dh = getComputedStyle(document.getElementById('tourDragHandle')).display;
      const titleDisp = getComputedStyle(document.getElementById('tourTitle')).display;
      const badge = document.getElementById('tourBadge').getBoundingClientRect();
      const headR = document.querySelector('#tourOverlay .tourHeadR').getBoundingClientRect();
      return {
        t: window.__v2.tour,
        topBar, dock, dh, titleDisp,
        badgeRight: badge.right, headRLeft: headR.left,
        ovTop: ov.top, ovBot: ov.bottom, ovH: ov.height,
        sw: document.documentElement.scrollWidth, iw: window.innerWidth,
        t2dHid: document.getElementById('tour2dBtn').hidden,
        foldVis: !document.getElementById('tourFoldBtn').hidden,
      };
    }""")
    assert_true(mob_s1["t"]["active"] and (not mob_s1["t"]["bilingual"]) and (not mob_s1["t"]["mobFolded"]) and
                mob_s1["topBar"] == "none" and mob_s1["dock"] == "none" and mob_s1["dh"] == "none" and mob_s1["titleDisp"] == "none" and
                mob_s1["badgeRight"] <= mob_s1["headRLeft"] - 1 and
                mob_s1["t2dHid"] and mob_s1["foldVis"] and mob_s1["sw"] <= mob_s1["iw"] + 1 and mob_s1["ovH"] <= 230,
                f"Expected compact mobile cinema tour Stage 1 at 390x580: {mob_s1}")
    mob_page.locator('#tourPills button[data-tidx="2"]').click()
    mob_page.wait_for_timeout(120)
    mob_page.locator('#tourFoldBtn').click()
    mob_page.wait_for_timeout(80)
    mob_folded = mob_page.evaluate("({ folded: window.__v2.tour.mobFolded, ovH: document.getElementById('tourOverlay').getBoundingClientRect().height, pillsDisp: getComputedStyle(document.getElementById('tourPills')).display })")
    assert_true(mob_folded["folded"] and mob_folded["pillsDisp"] == "none" and mob_folded["ovH"] <= 85,
                f"Expected #tourFoldBtn to collapse card to mini playback bar: {mob_folded}")
    mob_page.locator('#tourFoldBtn').click()
    mob_page.wait_for_timeout(80)
    mob_page.locator('#tourPills button[data-tidx="5"]').click()
    mob_page.wait_for_timeout(180)
    mob_s6 = mob_page.evaluate("""() => {
      const ov = document.getElementById('tourOverlay').getBoundingClientRect();
      const s2 = document.getElementById('stage2d').getBoundingClientRect();
      const ctrlDisp = getComputedStyle(document.querySelector('#stage2d .s2CtrlBar')).display;
      const badge = document.getElementById('tourBadge').getBoundingClientRect();
      const headR = document.querySelector('#tourOverlay .tourHeadR').getBoundingClientRect();
      return {
        idx: window.__v2.tour.stageIndex,
        s2Open: window.__v2.stage2dOpen,
        t2dHid: document.getElementById('tour2dBtn').hidden,
        ctrlDisp,
        badgeRight: badge.right, headRLeft: headR.left,
        s2Top: s2.top, s2Bot: s2.bottom, s2H: s2.height,
        ovTop: ov.top, ovH: ov.height,
        free3dH: s2.top,
      };
    }""")
    assert_true(mob_s6["idx"] == 5 and mob_s6["s2Open"] and (not mob_s6["t2dHid"]) and mob_s6["ctrlDisp"] == "none" and
                mob_s6["badgeRight"] <= mob_s6["headRLeft"] - 1 and
                mob_s6["s2H"] <= 145 and mob_s6["s2Bot"] <= mob_s6["ovTop"] + 2 and mob_s6["free3dH"] >= 165,
                f"Expected unobstructed 3D zone + docked minimal 2D ray strip in Stage 6 on 390x580: {mob_s6}")
    mob_page.locator('#tour2dBtn').click()
    mob_page.wait_for_timeout(80)
    assert_true(not mob_page.evaluate("window.__v2.stage2dOpen"), "Expected #tour2dBtn to hide Stage 6 2D diagram on mobile")
    mob_page.locator('#tourClose').click()
    mob_page.wait_for_timeout(120)
    assert_true(mob_page.evaluate("!window.__v2.tour.active && getComputedStyle(document.getElementById('topBar')).display !== 'none'"),
                "Expected mobile exit tour to restore #topBar")
    mob_page.close()
    mob_ctx.close()

    clearcoat_warns = [w for w in warns if "clearcoat" in w.lower()]
    assert_true(len(errors) == 0 and len(file_errs) == 0 and len(mob_errs) == 0 and len(a_errs) == 0 and len(clearcoat_warns) == 0,
                f"Console/Page errors or clearcoat warnings: errors={errors + file_errs + mob_errs + a_errs}, clearcoat_warns={clearcoat_warns}")
    print("ALL V2 PLAYWRIGHT CHECKS PASSED:", {
        "glb_parts": glb_cnt, "fovea_stats": fovea_stats, "sliders_aria_count": len(sliders_aria), "ipad_1180_s2": ipad_s2,
        "auto_acc_250mm": ac1, "drag_auto_acc": ac2,
        "spectacle_pray1_ySpec_yCornea": [pray1_pts[4], pray1_pts[7]],
        "concave_drag": f"{ccv_before['u']}->{ccv_after['u']}, h:{ccv_before['ho']}->{ccv_after['ho']}",
        "inf_point_label": inf_g["imgLabel"],
        "file_fallback_mode": f_mode,
    })
    browser.close()
