/* 农业政策文本挖掘分析平台 · 前端交互（组员3）
   仅负责导航高亮、滚动进度、出现动画等轻量交互；图表由 pyecharts 生成。 */
(function () {
  "use strict";

  var doc = document;
  var root = doc.documentElement;
  var body = doc.body;

  /* ---------------- 出现动画 ---------------- */
  var revealItems = Array.prototype.slice.call(doc.querySelectorAll(".reveal"));
  if ("IntersectionObserver" in window) {
    var revealObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            revealObserver.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.06, rootMargin: "0px 0px -6% 0px" }
    );
    revealItems.forEach(function (item) {
      revealObserver.observe(item);
    });
  } else {
    revealItems.forEach(function (item) {
      item.classList.add("is-visible");
    });
  }

  /* ---------------- 导航高亮 / 进度条 / 回到顶部 ---------------- */
  var sections = ["overview", "features", "topics", "evolution", "tracks"]
    .map(function (id) {
      return doc.getElementById(id);
    })
    .filter(Boolean);
  var navAnchors = Array.prototype.slice.call(doc.querySelectorAll("#navLinks a"));
  var progressBar = doc.getElementById("scrollProgress");
  var toTop = doc.getElementById("toTop");
  var ticking = false;

  function setActive(id) {
    navAnchors.forEach(function (a) {
      var isActive = a.getAttribute("href") === "#" + id;
      a.classList.toggle("is-active", isActive);
      if (isActive) {
        a.setAttribute("aria-current", "true");
      } else {
        a.removeAttribute("aria-current");
      }
    });
  }

  function updateOnScroll() {
    var scrollTop = window.pageYOffset || root.scrollTop || 0;
    var maxScroll = Math.max(1, root.scrollHeight - window.innerHeight);
    var progress = Math.min(1, Math.max(0, scrollTop / maxScroll));
    if (progressBar) {
      progressBar.style.width = (progress * 100).toFixed(2) + "%";
    }
    if (toTop) {
      toTop.classList.toggle("is-visible", scrollTop > 560);
    }

    // 视口上方 1/3 处的最后一个模块视为当前模块
    var probe = scrollTop + window.innerHeight * 0.32;
    var current = sections.length ? sections[0].id : "";
    sections.forEach(function (section) {
      if (section.offsetTop <= probe) {
        current = section.id;
      }
    });
    // 滚动到底部时强制高亮最后一个模块
    if (scrollTop + window.innerHeight >= root.scrollHeight - 6 && sections.length) {
      current = sections[sections.length - 1].id;
    }
    if (scrollTop < 180 && sections.length) {
      current = sections[0].id;
    }
    if (current) {
      setActive(current);
    }
    ticking = false;
  }

  function onScroll() {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(updateOnScroll);
    }
  }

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
    navAnchors.forEach(function (a) {
      a.addEventListener("click", function () {
        navLinks.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
      });
    });
    doc.addEventListener("click", function (event) {
      if (
        navLinks.classList.contains("is-open") &&
        !navLinks.contains(event.target) &&
        !navToggle.contains(event.target)
      ) {
        navLinks.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ---------------- 图表在字体加载后自适应一次 ---------------- */
  if (doc.fonts && doc.fonts.ready) {
    doc.fonts.ready.then(function () {
      window.dispatchEvent(new Event("resize"));
    });
  }
})();
