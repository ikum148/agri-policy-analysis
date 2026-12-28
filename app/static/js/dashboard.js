/* 农业政策文本挖掘分析平台 · 前端交互（组员3）
   基础：导航高亮、滚动进度、出现动画、移动端菜单。
   第五天增强：全局年份筛选、LDA 主题点击切换、热力图指标切换、折线时间轴联动、
   图表数据下载链接、政策原文检索、原文证据定位高亮。 */
(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;
  var body = doc.body;
  var dataEl = doc.getElementById("dashboardData");
  var payload = dataEl ? JSON.parse(dataEl.textContent) : null;
  var COLORS = (payload && payload.colors) || { primary: "#1F5F55", primaryMid: "#4F867B", primaryLight: "#B9CEC7", accent: "#A6583E", ink: "#2F403A", muted: "#687873", grid: "#E3E8E4", font: '"Microsoft YaHei", sans-serif' };
  var state = { year: null, topic: (payload && payload.defaultTopic) || 3, heatMetric: "strength" };

  /* ---------------- 出现动画 ---------------- */
  var revealItems = Array.prototype.slice.call(doc.querySelectorAll(".reveal"));
  if ("IntersectionObserver" in window) {
    var revealObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { entry.target.classList.add("is-visible"); revealObserver.unobserve(entry.target); }
      });
    }, { threshold: 0.04, rootMargin: "0px 0px -4% 0px" });
    revealItems.forEach(function (item) { revealObserver.observe(item); });
  } else {
    revealItems.forEach(function (item) { item.classList.add("is-visible"); });
  }

  /* ---------------- 导航高亮 / 进度条 / 回到顶部 ---------------- */
  var sections = ["overview", "features", "topics", "evolution", "tracks", "policy-search"].map(function (id) { return doc.getElementById(id); }).filter(Boolean);
  var navAnchors = Array.prototype.slice.call(doc.querySelectorAll("#navLinks a"));
  var progressBar = doc.getElementById("scrollProgress");
  var toTop = doc.getElementById("toTop");
  var ticking = false;
  function setActive(id) {
    navAnchors.forEach(function (a) {
      var isActive = a.getAttribute("href") === "#" + id;
      a.classList.toggle("is-active", isActive);
      if (isActive) { a.setAttribute("aria-current", "true"); } else { a.removeAttribute("aria-current"); }
    });
  }
  function updateOnScroll() {
    var scrollTop = window.pageYOffset || root.scrollTop || 0;
    var maxScroll = Math.max(1, root.scrollHeight - window.innerHeight);
    if (progressBar) { progressBar.style.width = (Math.min(1, Math.max(0, scrollTop / maxScroll)) * 100).toFixed(2) + "%"; }
    if (toTop) { toTop.classList.toggle("is-visible", scrollTop > 560); }
    var probe = scrollTop + window.innerHeight * 0.32;
    var current = sections.length ? sections[0].id : "";
    sections.forEach(function (section) { if (section.offsetTop <= probe) { current = section.id; } });
    if (scrollTop + window.innerHeight >= root.scrollHeight - 6 && sections.length) { current = sections[sections.length - 1].id; }
    if (scrollTop < 180 && sections.length) { current = sections[0].id; }
    if (current) { setActive(current); }
    ticking = false;
  }
  function onScroll() { if (!ticking) { ticking = true; window.requestAnimationFrame(updateOnScroll); } }
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  updateOnScroll();

  /* ---------------- 移动端导航 ---------------- */
  var navToggle = doc.getElementById("navToggle");
  var navLinks = doc.getElementById("navLinks");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", function () {
      var open = navLinks.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
      navToggle.setAttribute("aria-label", open ? "收起导航" : "展开导航");
    });
    navAnchors.forEach(function (a) { a.addEventListener("click", function () { navLinks.classList.remove("is-open"); navToggle.setAttribute("aria-expanded", "false"); }); });
    doc.addEventListener("click", function (event) {
      if (navLinks.classList.contains("is-open") && !navLinks.contains(event.target) && !navToggle.contains(event.target)) {
        navLinks.classList.remove("is-open"); navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ======================================================================
     工具函数
     ====================================================================== */
  function chartOf(selector) {
    var el = doc.querySelector(selector + " .chart-container");
    if (!el || !window.echarts) { return null; }
    return window.echarts.getInstanceByDom(el);
  }
  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]; });
  }
  function escapeRegExp(value) { return String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
  function highlightText(text, query) {
    var safe = escapeHtml(text);
    var terms = String(query || "").split(/\s+/).filter(Boolean).map(escapeHtml).sort(function (a, b) { return b.length - a.length; });
    if (!terms.length) { return safe; }
    try { return safe.replace(new RegExp("(" + terms.map(escapeRegExp).join("|") + ")", "gi"), "<mark>$1</mark>"); } catch (err) { return safe; }
  }
  function yearIndex() { return state.year === null ? -1 : payload.years.indexOf(Number(state.year)); }
  function numberFormat(value, digits) { return Number(value).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }); }
  function intFormat(value) { return Number(value).toLocaleString("en-US"); }
  if (!payload) { return; }

  /* ======================================================================
     1. 全局年份筛选
     ====================================================================== */
  var yearChips = Array.prototype.slice.call(doc.querySelectorAll(".year-chip"));
  var yearScope = doc.getElementById("yearScope");
  var lengthInst = chartOf("#chart-length");
  var annualInst = chartOf("#chart-annual");
  var trendInst = chartOf("#chart-trend");
  var heatInst = { strength: chartOf("#chart-heat-strength"), share: chartOf("#chart-heat-share") };
  var rawHeatData = {};

  function updateAnnualChart() {
    if (!annualInst) { return; }
    var selIdx = yearIndex();
    var rows = payload.yearCounts;
    annualInst.setOption({ series: [{ data: rows.map(function (row, i) {
      var color = selIdx < 0 ? (i === rows.length - 1 ? COLORS.primary : COLORS.primaryMid) : (i === selIdx ? COLORS.accent : COLORS.primaryLight);
      return { value: row.count, itemStyle: { color: color, borderRadius: [2, 2, 0, 0] }, label: { show: true, position: "top", formatter: String(row.count), color: selIdx >= 0 && i !== selIdx ? COLORS.muted : "#2F403A", fontSize: 12, fontWeight: "bold", fontFamily: COLORS.font } };
    }) }] });
  }
  function updateLengthChart() {
    if (!lengthInst) { return; }
    var y = state.year === null ? null : String(state.year);
    var hist = y === null ? payload.length.all : payload.length.byYear[y];
    var stats = y === null ? payload.length.stats.all : payload.length.stats[y];
    if (!hist || !stats) { return; }
    var maxVal = Math.max.apply(null, hist);
    var peak = hist.indexOf(maxVal);
    var yMax = Math.max(10, Math.ceil((maxVal * 1.07) / 10) * 10);
    lengthInst.setOption({ yAxis: { max: yMax }, series: [{ data: hist.map(function (count, i) {
      var isPeak = i === peak && count > 0;
      return { value: count, itemStyle: { color: isPeak ? COLORS.primary : "#7FA79D", borderRadius: [2, 2, 0, 0] }, label: { show: count > 0, position: "top", formatter: String(count), color: isPeak ? "#2F403A" : COLORS.muted, fontSize: 11, fontWeight: "bold", fontFamily: COLORS.font } };
    }) }] });
    doc.getElementById("lenMean").textContent = intFormat(Math.round(stats.mean));
    doc.getElementById("lenMedian").textContent = intFormat(Math.round(stats.median));
    doc.getElementById("lenMin").textContent = intFormat(stats.min);
    doc.getElementById("lenMax").textContent = intFormat(stats.max);
    doc.getElementById("lengthScopeText").textContent = "清洗后政策正文的字符数分布 · " + (y === null ? "全部年份" : y + " 年（" + stats.count + " 篇）") + " · 单位：篇";
  }
  function updateTrendZoom() {
    if (!trendInst) { return; }
    var idx = yearIndex();
    var last = payload.years.length - 1;
    var lo = idx < 0 ? 0 : Math.max(0, idx - 1);
    var hi = idx < 0 ? last : Math.min(last, idx + 1);
    // 两个 dataZoom：slider（时间轴）与 inside，均绑定 xAxis 0
    trendInst.setOption({ dataZoom: [{ startValue: lo, endValue: hi }, { startValue: lo, endValue: hi }] });
  }
  function dimHeat(metric) {
    var inst = heatInst[metric];
    if (!inst) { return; }
    if (!rawHeatData[metric]) {
      rawHeatData[metric] = (inst.getOption().series[0].data || []).map(function (d) { var v = Array.isArray(d) ? d : d.value; return v.slice(); });
    }
    var yi = yearIndex();
    inst.setOption({ series: [{ data: rawHeatData[metric].map(function (v) {
      var on = yi < 0 || Number(v[0]) === yi;
      return { value: v, itemStyle: { opacity: on ? 1 : 0.13 }, label: { show: on } };
    }) }] });
  }
  function updateHeatDownload() {
    var link = doc.getElementById("heatDownload");
    if (!link) { return; }
    var metric = state.heatMetric === "share" ? "topic_share" : "topic_strength";
    link.href = "/api/chart-data/" + metric + (state.year === null ? "" : "?year=" + encodeURIComponent(state.year));
    link.setAttribute("download", state.heatMetric === "share" ? "yearly_dominant_topic_share.csv" : "yearly_topic_strength.csv");
  }
  function updateTopicSlices() {
    var yi = yearIndex();
    Array.prototype.slice.call(doc.querySelectorAll("[data-topic-slice]")).forEach(function (el) {
      var number = el.getAttribute("data-topic-slice");
      var tid = "Topic " + number;
      var text;
      if (yi < 0) {
        text = "全部年份：总体平均强度 " + Number(payload.overall[tid]).toFixed(2) + "%";
      } else {
        var strength = payload.strength[tid][yi];
        var share = payload.share[tid][yi];
        text = state.year + " 年：平均强度 " + Number(strength).toFixed(2) + "% · 主导文档占比 " + Number(share).toFixed(2) + "%";
      }
      var target = el.querySelector(".slice-value");
      if (target) { target.textContent = text; }
    });
  }
  function updateDownloadLinks() {
    Array.prototype.slice.call(doc.querySelectorAll("[data-download]")).forEach(function (link) {
      var name = link.getAttribute("data-download");
      var params = [];
      if (state.year !== null && ["annual_counts", "length_distribution", "topic_trend"].indexOf(name) >= 0) { params.push("year=" + encodeURIComponent(state.year)); }
      link.href = "/api/chart-data/" + name + (params.length ? "?" + params.join("&") : "");
    });
  }
  function applyYear(value) {
    var old = state.year;
    state.year = value === null || value === "all" ? null : Number(value);
    yearChips.forEach(function (chip) {
      var cy = chip.getAttribute("data-year");
      var active = (cy === "all" && state.year === null) || (cy !== "all" && Number(cy) === state.year);
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-pressed", active ? "true" : "false");
    });
    if (state.year === null) {
      yearScope.textContent = "全部年份 · " + payload.yearCounts.reduce(function (sum, r) { return sum + r.count; }, 0) + " 篇政策";
    } else {
      var row = payload.yearCounts.filter(function (r) { return Number(r.year) === state.year; })[0];
      yearScope.textContent = state.year + " 年 · " + (row ? row.count : 0) + " 篇政策";
    }
    updateAnnualChart();
    updateLengthChart();
    updateTrendZoom();
    dimHeat("strength");
    dimHeat("share");
    updateHeatDownload();
    updateTopicSlices();
    updateDownloadLinks();
    if (old !== state.year) { runPolicySearch(); }
  }
  yearChips.forEach(function (chip) {
    chip.addEventListener("click", function () { applyYear(chip.getAttribute("data-year")); });
  });

  /* ======================================================================
     2. 主题点击切换（LDA 关键词工作台）
     ====================================================================== */
  var topicTabs = Array.prototype.slice.call(doc.querySelectorAll(".topic-tab"));
  function revealTopicTab(tab) {
    var strip = tab && tab.parentElement;
    if (!strip || strip.scrollWidth <= strip.clientWidth) { return; }
    var tr = tab.getBoundingClientRect(), sr = strip.getBoundingClientRect();
    if (tr.left < sr.left || tr.right > sr.right) {
      strip.scrollLeft += (tr.left - sr.left) - (strip.clientWidth - tab.offsetWidth) / 2;
    }
  }
  function activateTopic(number, focusTab) {
    number = Number(number);
    state.topic = number;
    topicTabs.forEach(function (tab) {
      var active = Number(tab.getAttribute("data-topic")) === number;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.setAttribute("tabindex", active ? "0" : "-1");
      if (active) { revealTopicTab(tab); if (focusTab) { tab.focus(); } }
    });
    Array.prototype.slice.call(doc.querySelectorAll("[data-topic-panel]")).forEach(function (panel) {
      var active = Number(panel.getAttribute("data-topic-panel")) === number;
      panel.hidden = !active;
      panel.classList.toggle("is-active", active);
      if (active) {
        var inst = chartOf("#topic-chart-" + number);
        if (inst) { window.requestAnimationFrame(function () { inst.resize(); }); }
      }
    });
  }
  topicTabs.forEach(function (tab, index) {
    tab.addEventListener("click", function () { activateTopic(tab.getAttribute("data-topic")); });
    tab.addEventListener("keydown", function (event) {
      var next = null;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") { next = (index + 1) % topicTabs.length; }
      if (event.key === "ArrowLeft" || event.key === "ArrowUp") { next = (index - 1 + topicTabs.length) % topicTabs.length; }
      if (event.key === "Home") { next = 0; }
      if (event.key === "End") { next = topicTabs.length - 1; }
      if (next !== null) { event.preventDefault(); activateTopic(topicTabs[next].getAttribute("data-topic"), true); }
    });
  });

  /* ======================================================================
     3. 热力图指标切换（平均主题强度 / 主导文档占比）
     ====================================================================== */
  var metricBtns = Array.prototype.slice.call(doc.querySelectorAll(".heat-control-btn, .metric-btn[data-heat-metric]"));
  var heatDesc = doc.getElementById("heatDescription");
  function setHeatMetric(metric) {
    state.heatMetric = metric;
    metricBtns.forEach(function (btn) { var active = btn.getAttribute("data-heat-metric") === metric; btn.classList.toggle("is-active", active); btn.setAttribute("aria-selected", active ? "true" : "false"); });
    Array.prototype.slice.call(doc.querySelectorAll("[data-heat-panel]")).forEach(function (panel) {
      var active = panel.getAttribute("data-heat-panel") === metric;
      panel.hidden = !active; panel.classList.toggle("is-active", active);
    });
    if (heatDesc) {
      heatDesc.textContent = metric === "share" ? "视图：主导文档占比 · 单元格为各主题主导文档数占当年文档总数的比例（%），颜色越深表示占比越高" : "视图：平均主题强度 · 单元格为年度平均主题概率（%），颜色越深表示强度越高";
    }
    updateHeatDownload();
    window.requestAnimationFrame(function () { if (heatInst[metric]) { heatInst[metric].resize(); } });
  }
  metricBtns.forEach(function (btn) { btn.addEventListener("click", function () { setHeatMetric(btn.getAttribute("data-heat-metric")); }); });

  /* ======================================================================
     4. 政策原文检索
     ====================================================================== */
  var searchForm = doc.getElementById("policySearchForm");
  var searchInput = doc.getElementById("policyQuery");
  var searchTopic = doc.getElementById("policyTopic");
  var searchReset = doc.getElementById("policySearchReset");
  var searchStatus = doc.getElementById("policySearchStatus");
  var searchResults = doc.getElementById("policyResults");
  var searchSeq = 0;
  var searchController = null;
  var searchHasRun = false;

  function renderSearchResults(data) {
    var query = data.query || "";
    var context = [];
    context.push(data.year && data.year !== "all" ? data.year + " 年" : "全部年份");
    if (data.topic && data.topic !== "all") { context.push("主导主题 " + data.topic); }
    var status = "在 <strong>" + (data.year && data.year !== "all" ? escapeHtml(data.year) + " 年" : "全部年份") + "</strong>";
    if (data.topic && data.topic !== "all") { status += "、" + escapeHtml(data.topic); }
    status += " 中共找到 <strong>" + data.total + "</strong> 篇匹配政策";
    if (query) { status += "（同时包含：<span class='status-query'>" + escapeHtml(query) + "</span>）"; }
    if (data.total > data.returned) { status += "，当前展示前 " + data.returned + " 篇"; }
    status += "。";
    searchStatus.innerHTML = status;
    if (!data.total) {
      searchResults.innerHTML = '<div class="search-empty"><strong>没有找到同时满足条件的政策。</strong><br>可以尝试：① 减少关键词或改用更短的词；② 将主导主题改回“全部”；③ 将年份切换为“全部年份”。</div>';
      return;
    }
    searchResults.innerHTML = data.results.map(function (r) {
      var meta = [];
      if (r.doc_number) { meta.push("文号：" + escapeHtml(r.doc_number)); }
      meta.push("来源：" + escapeHtml(r.source));
      return '<article class="search-item">' +
        '<div class="search-item-top"><span class="search-year">' + r.year + ' 年</span><span class="search-topic" style="color:' + escapeHtml(r.dominant_topic_color) + ';">主导 ' + escapeHtml(r.dominant_topic) + ' · ' + escapeHtml(r.dominant_topic_name) + '</span><span class="search-prob">主导概率 ' + Number(r.dominant_prob_pct).toFixed(2) + '%</span><span class="search-date">' + escapeHtml(r.publish_date) + '</span></div>' +
        '<button type="button" class="search-title search-open js-open-policy" data-policy-id="' + r.id + '" data-quote="' + escapeHtml(query.split(/\s+/).filter(Boolean)[0] || "") + '">' + highlightText(r.title, query) + '</button>' +
        '<p class="search-meta">' + meta.join(" · ") + '</p>' +
        '<p class="search-snippet">' + highlightText(r.snippet, query) + '</p>' +
        '<div class="search-actions"><button type="button" class="search-open js-open-policy" data-policy-id="' + r.id + '" data-quote="' + escapeHtml(query.split(/\s+/).filter(Boolean)[0] || "") + '">查看原文</button><a class="search-official" href="' + escapeHtml(r.url) + '" target="_blank" rel="noopener noreferrer">农业农村部官网原文 ↗</a></div>' +
        '</article>';
    }).join("") + (data.total > data.returned ? '<p class="search-more-hint">仅显示前 ' + data.returned + ' 篇，共 ' + data.total + ' 篇匹配。可增加关键词或选择主导主题以缩小范围。</p>' : "");
  }
  function runPolicySearch() {
    if (!searchInput || !searchStatus || !searchResults) { return; }
    searchHasRun = true;
    var seq = ++searchSeq;
    if (searchController) { searchController.abort(); }
    searchController = typeof AbortController !== "undefined" ? new AbortController() : null;
    var params = new URLSearchParams();
    var q = searchInput.value.trim();
    var topic = searchTopic ? searchTopic.value : "all";
    if (q) { params.set("q", q); }
    if (state.year !== null) { params.set("year", String(state.year)); }
    if (topic && topic !== "all") { params.set("topic", topic); }
    params.set("limit", "30");
    searchStatus.textContent = "正在检索政策原文…";
    searchResults.innerHTML = '<div class="search-loading">正在读取清洗后的政策全文并进行匹配…</div>';
    fetch("/api/policies/search?" + params.toString(), { signal: searchController ? searchController.signal : undefined, headers: { Accept: "application/json" } })
      .then(function (resp) { if (!resp.ok) { throw new Error("HTTP " + resp.status); } return resp.json(); })
      .then(function (data) { if (seq !== searchSeq) { return; } renderSearchResults(data); })
      .catch(function (err) {
        if (err && err.name === "AbortError") { return; }
        if (seq !== searchSeq) { return; }
        searchStatus.textContent = "检索暂时不可用，请稍后重试。";
        searchResults.innerHTML = '<div class="search-empty">无法读取政策索引：' + escapeHtml(err && err.message ? err.message : "未知错误") + '</div>';
      });
  }
  if (searchForm) {
    searchForm.addEventListener("submit", function (event) { event.preventDefault(); runPolicySearch(); });
    if (searchTopic) { searchTopic.addEventListener("change", runPolicySearch); }
    if (searchReset) {
      searchReset.addEventListener("click", function () {
        searchInput.value = ""; if (searchTopic) { searchTopic.value = "all"; }
        applyYear("all"); runPolicySearch(); searchInput.focus();
      });
    }
    Array.prototype.slice.call(doc.querySelectorAll(".suggest-chip")).forEach(function (chip) {
      chip.addEventListener("click", function () { searchInput.value = chip.getAttribute("data-q"); runPolicySearch(); });
    });
  }

  /* ======================================================================
     5. 政策原文 / 证据定位对话框
     ====================================================================== */
  var modal = doc.getElementById("policyModal");
  var modalPanel = modal ? modal.querySelector(".modal-panel") : null;
  var modalBody = doc.getElementById("modalBody");
  var modalTitle = doc.getElementById("modalTitle");
  var modalMeta = doc.getElementById("modalMeta");
  var modalNote = doc.getElementById("modalEvidenceNote");
  var modalKicker = doc.getElementById("modalKicker");
  var modalChars = doc.getElementById("modalChars");
  var modalOfficial = doc.getElementById("modalOfficial");
  var modalClose = doc.getElementById("modalClose");
  var lastFocused = null;
  var modalSeq = 0;
  function closeModal() {
    if (!modal || modal.hidden) { return; }
    modal.hidden = true; body.classList.remove("modal-open");
    if (lastFocused && typeof lastFocused.focus === "function") { lastFocused.focus(); }
  }
  function openPolicyModal(id, quote) {
    if (!modal || !id) { return; }
    lastFocused = doc.activeElement;
    var seq = ++modalSeq;
    modal.hidden = false; body.classList.add("modal-open");
    modalKicker.textContent = "政策原文";
    modalTitle.textContent = "正在读取政策原文…";
    modalMeta.textContent = ""; modalNote.className = "modal-evidence-note"; modalNote.textContent = "";
    modalBody.innerHTML = '<div class="search-loading">正在加载全文…</div>';
    modalChars.textContent = ""; modalOfficial.href = "#";
    if (modalPanel) { modalPanel.focus(); }
    var url = "/api/policy/" + encodeURIComponent(id) + (quote ? "?q=" + encodeURIComponent(quote) : "");
    fetch(url, { headers: { Accept: "application/json" } })
      .then(function (resp) { if (!resp.ok) { throw new Error("HTTP " + resp.status); } return resp.json(); })
      .then(function (data) {
        if (seq !== modalSeq) { return; }
        modalKicker.textContent = "政策原文 · ID " + data.id;
        modalTitle.textContent = data.title;
        modalMeta.innerHTML = '<span class="modal-topic" style="color:' + escapeHtml(data.dominant_topic_color) + ';">主导 ' + escapeHtml(data.dominant_topic) + ' · ' + escapeHtml(data.dominant_topic_name) + '</span>主导概率 ' + Number(data.dominant_prob_pct).toFixed(2) + '% · ' + escapeHtml(data.publish_date) + (data.doc_number ? " · " + escapeHtml(data.doc_number) : "") + " · " + escapeHtml(data.source);
        modalBody.innerHTML = data.content_html || "";
        modalOfficial.href = data.url;
        modalChars.textContent = "收录正文 " + intFormat(data.chars) + " 字";
        if (quote) {
          modalNote.className = "modal-evidence-note is-active";
          modalNote.textContent = data.highlight_found ? "证据定位：已在当前收录的原文正文中定位并高亮显示所引用的政策条款。" : "未能在当前收录正文中定位到该引文（可能位于附件或未纳入的文本），以下为完整收录原文。";
        }
        var mark = modalBody.querySelector("mark.evidence-hit");
        if (mark) {
          window.requestAnimationFrame(function () {
            var top = mark.getBoundingClientRect().top - modalBody.getBoundingClientRect().top + modalBody.scrollTop;
            modalBody.scrollTop = Math.max(0, top - Math.min(180, modalBody.clientHeight * 0.3));
            mark.classList.add("is-located");
          });
        } else { modalBody.scrollTop = 0; }
      })
      .catch(function (err) {
        if (seq !== modalSeq) { return; }
        modalTitle.textContent = "原文读取失败";
        modalBody.innerHTML = '<div class="search-empty">无法加载该政策：' + escapeHtml(err && err.message ? err.message : "未知错误") + "</div>";
      });
  }
  if (modal) {
    doc.addEventListener("click", function (event) {
      var opener = event.target.closest ? event.target.closest(".js-open-policy") : null;
      if (opener) { event.preventDefault(); openPolicyModal(opener.getAttribute("data-policy-id"), opener.getAttribute("data-quote") || ""); return; }
      var searchText = event.target.closest ? event.target.closest(".js-search-policy") : null;
      if (searchText && searchInput) {
        event.preventDefault(); searchInput.value = searchText.getAttribute("data-q") || ""; if (searchTopic) { searchTopic.value = "all"; }
        if (state.year !== null) { applyYear("all"); } else { runPolicySearch(); }
        var section = doc.getElementById("policy-search"); if (section) { section.scrollIntoView({ behavior: "smooth", block: "start" }); }
        window.setTimeout(function () { searchInput.focus({ preventScroll: true }); }, 420);
      }
      if (event.target.closest && event.target.closest("[data-close-modal]")) { closeModal(); }
    });
    if (modalClose) { modalClose.addEventListener("click", closeModal); }
    doc.addEventListener("keydown", function (event) { if (event.key === "Escape" && !modal.hidden) { event.preventDefault(); closeModal(); } });
    // 焦点留在对话框内（简单 Tab 循环）
    modal.addEventListener("keydown", function (event) {
      if (event.key !== "Tab") { return; }
      var focusable = [modalPanel, modalClose, modalOfficial, modalBody].filter(function (el) { return el && !el.disabled; });
      var idx = focusable.indexOf(doc.activeElement);
      if (idx < 0) { return; }
      if (event.shiftKey && idx === 0) { event.preventDefault(); focusable[focusable.length - 1].focus(); }
      else if (!event.shiftKey && idx === focusable.length - 1) { event.preventDefault(); focusable[0].focus(); }
    });
  }

  /* ---------------- 初始化 ---------------- */
  applyYear(null);
  setHeatMetric("strength");
  var initialTopicTab = doc.querySelector(".topic-tab.is-active");
  if (initialTopicTab) { revealTopicTab(initialTopicTab); }
  if (searchStatus) {
    searchStatus.innerHTML = '索引已就绪：共 <strong>' + ((payload.yearCounts || []).reduce(function (sum, row) { return sum + row.count; }, 0)) + '</strong> 篇政策原文。输入关键词，或选择年份 / 主导主题后开始检索；留空直接检索可浏览对应范围内的政策。';
  }
  if (doc.fonts && doc.fonts.ready) { doc.fonts.ready.then(function () { window.dispatchEvent(new Event("resize")); }); }
})();
