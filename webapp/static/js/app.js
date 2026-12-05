/* نظام سجل المتجر — تفاعلات الواجهة */
(function () {
  "use strict";

  var CSRF = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";

  /* ------------------------------------------------------------------ أدوات */
  function normalize(text) {
    return String(text || "")
      .toLowerCase()
      .replace(/[\u064B-\u0652]/g, "")
      .replace(/[أإآ]/g, "ا")
      .replace(/ة/g, "ه")
      .replace(/ى/g, "ي")
      .replace(/\s+/g, " ")
      .trim();
  }

  function api(url, options) {
    options = options || {};
    var init = {
      method: options.method || "POST",
      headers: {
        "X-CSRF-Token": CSRF,
        "X-Requested-With": "fetch",
        "Content-Type": "application/json"
      },
      credentials: "same-origin"
    };
    if (options.body !== undefined) init.body = JSON.stringify(options.body);
    return fetch(url, init).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok || data.ok === false) {
          throw new Error(data.error || "حدث خطأ غير متوقع.");
        }
        return data;
      });
    });
  }

  /* --------------------------------------------------------------- التنبيهات */
  function toast(message, kind) {
    var root = document.getElementById("toast-root");
    if (!root) return;
    var el = document.createElement("div");
    el.className = "toast " + (kind || "success");
    var icon = kind === "error" ? "#i-alert" : "#i-check";
    el.innerHTML =
      '<svg class="icon"><use href="' + icon + '"/></svg><span></span>' +
      '<button class="toast-close" type="button" aria-label="إغلاق">' +
      '<svg class="icon"><use href="#i-x"/></svg></button>';
    el.querySelector("span").textContent = message;
    el.querySelector(".toast-close").addEventListener("click", function () { el.remove(); });
    root.appendChild(el);
    setTimeout(function () {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      el.style.transition = "opacity .25s, transform .25s";
      setTimeout(function () { el.remove(); }, 260);
    }, 4600);
  }

  /* ----------------------------------------------------------------- المظهر */
  function applyTheme(theme, persist) {
    document.documentElement.setAttribute("data-theme", theme);
    if (persist) {
      try { localStorage.setItem("sejel-theme", theme); } catch (e) {}
    }
    var use = document.getElementById("theme-icon");
    if (use) use.setAttribute("href", theme === "dark" ? "#i-sun" : "#i-moon");
  }
  applyTheme(document.documentElement.getAttribute("data-theme") || "light", false);
  document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next, true);
    });
  });

  /* ------------------------------------------------------------ قائمة المستخدم */
  var userMenu = document.getElementById("user-menu");
  if (userMenu) {
    var userBtn = userMenu.querySelector("[data-user-menu]");
    userBtn.addEventListener("click", function (event) {
      event.stopPropagation();
      var open = userMenu.classList.toggle("open");
      userBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (event) {
      if (!userMenu.contains(event.target)) {
        userMenu.classList.remove("open");
        userBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ----------------------------------------------------------------- القائمة */
  document.querySelectorAll("[data-toggle-sidebar]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.body.classList.toggle("sidebar-open");
    });
  });
  document.addEventListener("click", function (event) {
    if (document.body.classList.contains("sidebar-open") && !event.target.closest("#sidebar") && !event.target.closest("[data-toggle-sidebar]")) {
      document.body.classList.remove("sidebar-open");
    }
  });

  /* ---------------------------------------------------------------- النوافذ */
  function openModal(id) {
    var modal = document.getElementById(id);
    if (modal) {
      modal.classList.add("open");
      var first = modal.querySelector("input, select, textarea, button:not([data-close-modal])");
      if (first) setTimeout(function () { first.focus(); }, 60);
    }
  }
  function closeModal(el) {
    var backdrop = el.closest(".modal-backdrop");
    if (backdrop) backdrop.classList.remove("open");
  }
  document.querySelectorAll("[data-open-modal]").forEach(function (btn) {
    btn.addEventListener("click", function () { openModal(btn.getAttribute("data-open-modal")); });
  });
  document.querySelectorAll("[data-close-modal]").forEach(function (btn) {
    btn.addEventListener("click", function () { closeModal(btn); });
  });
  document.querySelectorAll(".modal-backdrop").forEach(function (backdrop) {
    backdrop.addEventListener("click", function (event) {
      if (event.target === backdrop) backdrop.classList.remove("open");
    });
  });

  /* ------------------------------------------------------------------ التبويبات */
  document.querySelectorAll("[data-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      document.querySelectorAll("[data-tab]").forEach(function (t) { t.classList.remove("active"); });
      document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); });
      tab.classList.add("active");
      var panel = document.getElementById("panel-" + tab.getAttribute("data-tab"));
      if (panel) panel.classList.add("active");
    });
  });

  /* -------------------------------------------------------- إظهار كلمة المرور */
  document.querySelectorAll("[data-password-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = btn.parentElement.querySelector("input");
      if (!input) return;
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.querySelector("use").setAttribute("href", show ? "#i-eye-off" : "#i-eye");
      btn.setAttribute("aria-label", show ? "إخفاء كلمة المرور" : "إظهار كلمة المرور");
    });
  });

  /* ------------------------------------------------------ التصفية المتقدمة */
  var filterToggle = document.querySelector("[data-filter-toggle]");
  var filterPanel = filterToggle ? document.getElementById(filterToggle.getAttribute("aria-controls") || "filter-advanced") : null;
  if (filterToggle && filterPanel) {
    var updateFilterCount = function () {
      var count = 0;
      filterPanel.querySelectorAll("input, select").forEach(function (field) {
        if (field.type === "hidden" || field.disabled) return;
        if (String(field.value || "").trim() !== "") count += 1;
      });
      var badge = document.getElementById("filter-count");
      if (badge) {
        badge.textContent = count;
        badge.hidden = count === 0;
      }
      filterToggle.setAttribute("aria-expanded", filterPanel.hidden ? "false" : "true");
    };
    filterToggle.addEventListener("click", function () {
      filterPanel.hidden = !filterPanel.hidden;
      updateFilterCount();
      var label = filterToggle.querySelector("span");
      if (label) label.textContent = filterPanel.hidden ? "تصفية متقدمة" : "إخفاء التصفية";
    });
    filterPanel.addEventListener("change", updateFilterCount);
    filterPanel.addEventListener("input", updateFilterCount);
    updateFilterCount();
  }

  /* --------------------------------------------------------- النقر على السطر */
  document.querySelectorAll("tr[data-href]").forEach(function (row) {
    row.tabIndex = 0;
    row.addEventListener("click", function (event) {
      if (event.target.closest("a, button, input, select, textarea")) return;
      window.location = row.getAttribute("data-href");
    });
    row.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") {
        if (event.target.closest("a, button, input, select, textarea")) return;
        event.preventDefault();
        window.location = row.getAttribute("data-href");
      }
    });
  });

  /* ------------------------------------------------------------ لوحة الأوامر */
  var cmdk = document.getElementById("cmdk");
  var cmdkInput = document.getElementById("cmdk-input");
  var cmdkList = document.getElementById("cmdk-list");
  if (cmdk && cmdkInput && cmdkList) {
    var items = Array.prototype.slice.call(cmdkList.querySelectorAll(".cmdk-item"));
    var groups = Array.prototype.slice.call(cmdkList.querySelectorAll(".cmdk-group"));
    var activeIndex = -1;

    var quick = document.createElement("a");
    quick.className = "cmdk-item";
    quick.id = "cmdk-quick";
    quick.hidden = true;
    quick.innerHTML = '<svg class="icon"><use href="#i-store"/></svg><span></span>';
    cmdkList.insertBefore(quick, cmdkList.firstChild);

    var setActive = function (index) {
      var visible = items.filter(function (item) { return !item.hidden; });
      if (!visible.length) { activeIndex = -1; return; }
      activeIndex = (index + visible.length) % visible.length;
      items.forEach(function (item) { item.classList.remove("active"); });
      var current = visible[activeIndex];
      current.classList.add("active");
      if (current.scrollIntoView) current.scrollIntoView({ block: "nearest" });
    };

    var filterCmdk = function (query) {
      var q = normalize(query);
      items.forEach(function (item) {
        var haystack = normalize((item.getAttribute("data-search") || "") + " " + item.textContent);
        item.hidden = q !== "" && haystack.indexOf(q) === -1;
        item.classList.remove("active");
      });
      groups.forEach(function (group) {
        var next = group.nextElementSibling;
        var hasVisible = false;
        while (next && !next.classList.contains("cmdk-group")) {
          if (next.classList.contains("cmdk-item") && !next.hidden) hasVisible = true;
          next = next.nextElementSibling;
        }
        group.hidden = !hasVisible;
      });
      var numeric = /^[\d٠-٩]+$/.test(String(query).trim());
      quick.hidden = !numeric;
      if (numeric) {
        var digits = String(query).trim().replace(/[٠-٩]/g, function (d) {
          return String("٠١٢٣٤٥٦٧٨٩".indexOf(d));
        });
        quick.querySelector("span").textContent = "البحث عن المتجر رقم " + digits;
        quick.setAttribute("href", "/stores?store_number=" + digits);
      }
      var visible = items.filter(function (item) { return !item.hidden; });
      if (!numeric && visible.length) {
        setActive(0);
      } else {
        activeIndex = -1;
      }
    };

    var openCmdk = function () {
      cmdk.classList.add("open");
      cmdk.setAttribute("aria-hidden", "false");
      cmdkInput.value = "";
      filterCmdk("");
      setTimeout(function () { cmdkInput.focus(); }, 30);
    };
    var closeCmdk = function () {
      cmdk.classList.remove("open");
      cmdk.setAttribute("aria-hidden", "true");
    };

    document.querySelectorAll("[data-cmdk-open]").forEach(function (btn) {
      btn.addEventListener("click", openCmdk);
    });
    cmdk.addEventListener("click", function (event) {
      if (event.target === cmdk) closeCmdk();
    });
    cmdkInput.addEventListener("input", function () { filterCmdk(cmdkInput.value); });
    cmdkInput.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown") { event.preventDefault(); setActive(activeIndex + 1); }
      else if (event.key === "ArrowUp") { event.preventDefault(); setActive(activeIndex - 1); }
      else if (event.key === "Enter") {
        event.preventDefault();
        var current = items.filter(function (item) { return !item.hidden; })[activeIndex];
        if (current) window.location = current.getAttribute("href");
        else if (!quick.hidden) window.location = quick.getAttribute("href");
      } else if (event.key === "Escape") {
        closeCmdk();
      }
    });
    document.addEventListener("keydown", function (event) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (cmdk.classList.contains("open")) closeCmdk(); else openCmdk();
      }
      if (event.key === "Escape") {
        closeCmdk();
        if (userMenu) userMenu.classList.remove("open");
      }
    });
  }

  /* ------------------------------------------------------------- معالج المتجر */
  var wizard = document.getElementById("store-form");
  if (wizard) {
    var currentStep = 1;
    var panels = wizard.querySelectorAll(".wizard-panel");
    var indicators = wizard.querySelectorAll(".wizard-step-indicator");
    var nextBtn = document.getElementById("next-step");
    var prevBtn = document.getElementById("prev-step");
    var submitBtn = document.getElementById("submit-store");

    var showStep = function (n) {
      currentStep = n;
      panels.forEach(function (p) {
        p.classList.toggle("active", parseInt(p.getAttribute("data-step"), 10) === n);
      });
      indicators.forEach(function (ind) {
        var step = parseInt(ind.getAttribute("data-step-indicator"), 10);
        ind.classList.toggle("active", step === n);
        ind.classList.toggle("done", step < n);
      });
      if (prevBtn) prevBtn.disabled = n === 1;
      if (nextBtn) nextBtn.hidden = n === 3;
      if (submitBtn) submitBtn.hidden = n !== 3;
      window.scrollTo({ top: 0, behavior: "smooth" });
    };

    var formObject = function () {
      var data = {};
      new FormData(wizard).forEach(function (value, key) { data[key] = value; });
      return data;
    };

    var renderCheck = function (check) {
      var box = document.getElementById("duplicate-result");
      if (!box) return;
      box.innerHTML = "";
      if (check.exact_number) {
        box.innerHTML += '<div class="alert alert-danger"><svg class="icon"><use href="#i-alert"/></svg><span>رقم المتجر مكرر — مسجل مسبقًا: ' + check.exact_number.store_number + "</span></div>";
      }
      if (check.exact_fingerprint) {
        box.innerHTML += '<div class="alert alert-danger"><svg class="icon"><use href="#i-alert"/></svg><span>بصمة الموقع مطابقة للمتجر رقم ' + check.exact_fingerprint.store_number + " — لا يمكن الحفظ.</span></div>";
      }
      if (check.partial_matches && check.partial_matches.length) {
        var lines = check.partial_matches.slice(0, 5).map(function (m) {
          return "<li>رقم " + m.store_number + " — " + (m.address || "") + "</li>";
        }).join("");
        box.innerHTML += '<div class="alert alert-warning"><svg class="icon"><use href="#i-alert"/></svg><div><strong>تطابق جزئي محتمل:</strong><ul class="alert-list">' + lines + "</ul></div></div>";
      }
      (check.warnings || []).forEach(function (w) {
        box.innerHTML += '<div class="alert alert-warning"><svg class="icon"><use href="#i-info"/></svg><span>' + w + "</span></div>";
      });
      (check.name_warnings || []).forEach(function (w) {
        box.innerHTML += '<div class="alert alert-warning"><svg class="icon"><use href="#i-info"/></svg><span>' + w.message + "</span></div>";
      });
    };

    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        if (currentStep === 1) {
          var number = wizard.querySelector('[name="store_number"]');
          var address = wizard.querySelector('[name="address"]');
          if (!number.value.trim()) { toast("رقم المتجر إلزامي.", "error"); number.focus(); return; }
          if (!address.value.trim()) { toast("العنوان إلزامي.", "error"); address.focus(); return; }
          api("/api/stores/duplicate-check", { body: formObject() }).then(function (data) {
            renderCheck(data.check);
            var check = data.check;
            if (check.exact_number || check.exact_fingerprint) return;
            if (check.partial_matches && check.partial_matches.length) {
              var override = document.getElementById("f-override_reason") || document.getElementById("override_reason");
              if (override) {
                if (!override.value.trim()) {
                  toast("أدخل سبب تجاوز التطابق الجزئي للمتابعة.", "error");
                  override.focus();
                  return;
                }
              } else {
                toast("لا تملك صلاحية تجاوز التطابق الجزئي.", "error");
                return;
              }
            }
            showStep(2);
          }).catch(function (err) { toast(err.message, "error"); });
          return;
        }
        if (currentStep === 2) { showStep(3); return; }
        if (currentStep === 3 && wizard.requestSubmit) wizard.requestSubmit();
      });
    }
    if (prevBtn) prevBtn.addEventListener("click", function () { if (currentStep > 1) showStep(currentStep - 1); });
  }

  /* ------------------------------------------------------------- إجراءات المتجر */
  var editForm = document.getElementById("edit-form");
  var saveEdit = document.getElementById("save-edit");
  if (saveEdit && editForm) {
    saveEdit.addEventListener("click", function () {
      var data = {};
      new FormData(editForm).forEach(function (v, k) { data[k] = v; });
      saveEdit.disabled = true;
      api("/api/stores/" + editForm.getAttribute("data-store-id") + "/edit", { body: data })
        .then(function (res) { toast(res.message || "تم الحفظ."); setTimeout(function () { location.reload(); }, 700); })
        .catch(function (err) { toast(err.message, "error"); saveEdit.disabled = false; });
    });
  }

  var flagsForm = document.getElementById("flags-form");
  var saveFlags = document.getElementById("save-flags");
  if (saveFlags && flagsForm) {
    saveFlags.addEventListener("click", function () {
      var data = {};
      new FormData(flagsForm).forEach(function (v, k) { data[k] = v; });
      saveFlags.disabled = true;
      api("/api/stores/" + flagsForm.getAttribute("data-store-id") + "/flags", { body: data })
        .then(function (res) { toast(res.message || "تم التحديث."); setTimeout(function () { location.reload(); }, 700); })
        .catch(function (err) { toast(err.message, "error"); saveFlags.disabled = false; });
    });
  }

  var correctionForm = document.getElementById("correction-form");
  var submitCorrection = document.getElementById("submit-correction");
  if (submitCorrection && correctionForm) {
    var fieldSelect = document.getElementById("correction-field");
    var currentInput = document.getElementById("correction-current");
    if (fieldSelect && currentInput) {
      var syncCurrent = function () {
        var opt = fieldSelect.selectedOptions[0];
        currentInput.value = opt ? (opt.getAttribute("data-current") || "") : "";
      };
      fieldSelect.addEventListener("change", syncCurrent);
      syncCurrent();
    }
    submitCorrection.addEventListener("click", function () {
      var data = {};
      new FormData(correctionForm).forEach(function (v, k) { data[k] = v; });
      if (!data.proposed_value || !data.proposed_value.trim()) { toast("القيمة المقترحة إلزامية.", "error"); return; }
      if (!data.reason || data.reason.trim().length < 3) { toast("سبب التصحيح إلزامي.", "error"); return; }
      submitCorrection.disabled = true;
      api("/api/stores/" + correctionForm.getAttribute("data-store-id") + "/corrections", { body: data })
        .then(function (res) { toast(res.message || "تم إرسال الطلب."); setTimeout(function () { location.reload(); }, 900); })
        .catch(function (err) { toast(err.message, "error"); submitCorrection.disabled = false; });
    });
  }

  var deactivateForm = document.getElementById("deactivate-form");
  var submitDeactivate = document.getElementById("submit-deactivate");
  if (submitDeactivate && deactivateForm) {
    submitDeactivate.addEventListener("click", function () {
      var reason = document.getElementById("deactivate-reason").value.trim();
      if (reason.length < 3) { toast("سبب الإبطال إلزامي.", "error"); return; }
      submitDeactivate.disabled = true;
      api("/api/stores/" + deactivateForm.getAttribute("data-store-id") + "/deactivate", { body: { reason: reason } })
        .then(function (res) { toast(res.message || "تم الإبطال."); setTimeout(function () { location.reload(); }, 900); })
        .catch(function (err) { toast(err.message, "error"); submitDeactivate.disabled = false; });
    });
  }

  /* ------------------------------------------------------------------ الموظفون */
  var employeeForm = document.getElementById("employee-form");
  var saveEmployee = document.getElementById("save-employee");
  if (saveEmployee && employeeForm) {
    saveEmployee.addEventListener("click", function () {
      var data = {};
      new FormData(employeeForm).forEach(function (v, k) { data[k] = v; });
      saveEmployee.disabled = true;
      api("/api/employees", { body: data })
        .then(function (res) {
          toast(res.message || "تم إنشاء الحساب.");
          employeeForm.reset();
          closeModal(saveEmployee);
          setTimeout(function () { location.reload(); }, 1200);
        })
        .catch(function (err) { toast(err.message, "error"); saveEmployee.disabled = false; });
    });
  }

  var resetForm = document.getElementById("reset-form");
  var confirmReset = document.getElementById("confirm-reset");
  var pendingResetId = null;
  if (confirmReset && resetForm) {
    confirmReset.addEventListener("click", function () {
      if (!pendingResetId) return;
      var data = {};
      new FormData(resetForm).forEach(function (v, k) { data[k] = v; });
      confirmReset.disabled = true;
      api("/api/employees/" + pendingResetId + "/reset-password", { body: data })
        .then(function (res) { toast(res.message || "تم التعيين."); closeModal(confirmReset); setTimeout(function () { location.reload(); }, 1200); })
        .catch(function (err) { toast(err.message, "error"); confirmReset.disabled = false; });
    });
  }

  document.querySelectorAll("[data-employee-action]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var action = btn.getAttribute("data-employee-action");
      var id = btn.getAttribute("data-id");
      var name = btn.getAttribute("data-name") || "";
      if (action === "reset-password") {
        pendingResetId = id;
        var target = document.getElementById("reset-target");
        if (target) target.textContent = name;
        var idField = document.getElementById("reset-id");
        if (idField) idField.value = id;
        var input = document.getElementById("reset-password");
        if (input) input.value = "";
        openModal("reset-modal");
        return;
      }
      var messages = {
        "force-change": "فرض تغيير كلمة المرور عند الدخول التالي؟",
        "unlock": "فتح قفل الحساب؟",
        "deactivate": "تعطيل الحساب؟ لن يتمكن الموظف من الدخول.",
        "activate": "تفعيل الحساب؟"
      };
      if (!window.confirm(messages[action] || "تنفيذ العملية؟")) return;
      api("/api/employees/" + id + "/" + action, { body: {} })
        .then(function (res) { toast(res.message || "تم تنفيذ العملية."); setTimeout(function () { location.reload(); }, 900); })
        .catch(function (err) { toast(err.message, "error"); });
    });
  });

  document.querySelectorAll("[data-employee-activity]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var id = btn.getAttribute("data-employee-activity");
      var target = document.getElementById("activity-target");
      var body = document.getElementById("activity-body");
      if (target) target.textContent = btn.getAttribute("data-name") || "";
      if (body) body.innerHTML = '<div class="empty"><p>جارٍ التحميل…</p></div>';
      openModal("activity-modal");
      fetch("/api/employees/" + id + "/activity", { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          var rows = (data.audit || []).slice(0, 30);
          if (!rows.length) { body.innerHTML = '<div class="empty"><p>لا يوجد نشاط مسجل.</p></div>'; return; }
          body.innerHTML = rows.map(function (item) {
            return '<div class="timeline-item"><div class="timeline-dot"></div><div class="timeline-body">' +
              '<div class="timeline-top"><strong>' + (item.action || "") + '</strong><time>' + (item.occurred_at || "").slice(0, 16).replace("T", " ") + "</time></div>" +
              "<p>" + (item.reason || item.field || "") + "</p></div></div>";
          }).join("");
        })
        .catch(function () { if (body) body.innerHTML = '<div class="empty"><p>تعذر تحميل النشاط.</p></div>'; });
    });
  });

  /* ------------------------------------------------------------------ التصحيحات */
  var reviewForm = document.getElementById("review-form");
  var confirmReview = document.getElementById("confirm-review");
  if (confirmReview && reviewForm) {
    var decision = "approve";
    document.querySelectorAll("[data-correction-approve]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        decision = "approve";
        document.getElementById("review-id").value = btn.getAttribute("data-correction-approve");
        document.getElementById("review-decision").value = "approve";
        document.getElementById("review-title").textContent = "اعتماد طلب التصحيح";
        document.getElementById("review-note").value = "";
        openModal("review-modal");
      });
    });
    document.querySelectorAll("[data-correction-reject]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        decision = "reject";
        document.getElementById("review-id").value = btn.getAttribute("data-correction-reject");
        document.getElementById("review-decision").value = "reject";
        document.getElementById("review-title").textContent = "رفض طلب التصحيح";
        document.getElementById("review-note").value = "";
        openModal("review-modal");
      });
    });
    confirmReview.addEventListener("click", function () {
      var id = document.getElementById("review-id").value;
      var note = document.getElementById("review-note").value.trim();
      confirmReview.disabled = true;
      api("/api/corrections/" + id + "/" + decision, { body: { note: note } })
        .then(function (res) { toast(res.message || "تمت المراجعة."); setTimeout(function () { location.reload(); }, 900); })
        .catch(function (err) { toast(err.message, "error"); confirmReview.disabled = false; });
    });
  }

  /* ------------------------------------------------------------- رفع الملفات */
  var fileInput = document.getElementById("import-file");
  if (fileInput) {
    fileInput.addEventListener("change", function () {
      var zone = fileInput.closest(".dropzone");
      var strong = zone ? zone.querySelector("strong") : null;
      if (strong) strong.textContent = fileInput.files.length ? fileInput.files[0].name : "اختر ملف Excel";
    });
  }


  /* --------------------------------------------------------- توليد العنوان */
  (function initAddress() {
    var preview = document.getElementById("address-preview");
    if (!preview) return;
    var manual = document.getElementById("address-manual");
    var fields = ["governorate", "neighborhood", "street", "building", "minutes_number",
                  "minutes_suffix", "subdivision_number", "subdivision_suffix", "doors", "real_estate_area"];
    var value = function (name) {
      var el = document.querySelector('[name="' + name + '"]');
      return el ? el.value.trim() : "";
    };
    var build = function () {
      var prefix = [value("governorate"), value("neighborhood"), value("street"), value("building")]
        .filter(Boolean).join(" - ");
      var details = [];
      if (value("minutes_number")) {
        details.push("محضر " + value("minutes_number") + (value("minutes_suffix") ? " " + value("minutes_suffix") : ""));
      }
      if (value("subdivision_number")) {
        details.push("مقسم " + value("subdivision_number") + (value("subdivision_suffix") ? " " + value("subdivision_suffix") : ""));
      }
      if (value("doors")) details.push("أبواب " + value("doors"));
      if (value("real_estate_area")) details.push("منطقة عقارية " + value("real_estate_area"));
      return prefix && details.length ? prefix + "، " + details.join("، ") : (prefix || details.join("، "));
    };
    var refresh = function () {
      if (manual && manual.checked) return;
      preview.value = build();
    };
    fields.forEach(function (name) {
      var el = document.querySelector('[name="' + name + '"]');
      if (el) {
        el.addEventListener("input", refresh);
        el.addEventListener("change", refresh);
      }
    });
    if (manual) {
      manual.addEventListener("change", function () {
        preview.readOnly = !manual.checked;
        if (!manual.checked) refresh();
        else preview.focus();
      });
    }
    refresh();
  })();

  /* --------------------------------------------------------- إدخال الأبواب */
  document.querySelectorAll(".tag-input").forEach(function (box) {
    var name = box.getAttribute("data-tag-name");
    var hidden = document.getElementById("f-" + name);
    var entry = box.querySelector(".tag-entry");
    var chips = (hidden && hidden.value ? hidden.value : "").split(" - ").filter(Boolean);

    var render = function () {
      box.querySelectorAll(".tag-chip").forEach(function (chip) { chip.remove(); });
      chips.forEach(function (chip, index) {
        var el = document.createElement("span");
        el.className = "tag-chip";
        el.innerHTML = "<span></span><button type=\"button\" aria-label=\"إزالة\"><svg class=\"icon\"><use href=\"#i-x\"/></svg></button>";
        el.querySelector("span").textContent = chip;
        el.querySelector("button").addEventListener("click", function () {
          chips.splice(index, 1);
          render();
        });
        box.insertBefore(el, entry);
      });
      if (hidden) hidden.value = chips.join(" - ");
    };

    var add = function () {
      var raw = entry.value.trim();
      if (!raw) return;
      raw.split(/[،,_+|\/]+/).map(function (part) { return part.trim(); }).filter(Boolean).forEach(function (part) {
        part = part.replace(/\s*-\s*/g, "-");
        if (chips.indexOf(part) === -1) chips.push(part);
      });
      entry.value = "";
      render();
    };

    entry.addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === "," || event.key === "،") {
        event.preventDefault();
        add();
      } else if (event.key === "Backspace" && !entry.value && chips.length) {
        chips.pop();
        render();
      }
    });
    entry.addEventListener("blur", add);
    render();
  });

  /* --------------------------------------------------------- الاقتراحات التلقائية */
  document.querySelectorAll("[data-suggest]").forEach(function (input) {
    var field = input.getAttribute("data-suggest");
    var listId = input.getAttribute("list");
    var timer = null;
    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        fetch("/api/suggest?field=" + encodeURIComponent(field) + "&q=" + encodeURIComponent(input.value), { credentials: "same-origin" })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            var list = listId ? document.getElementById(listId) : null;
            if (!list) return;
            list.innerHTML = "";
            (data.values || []).forEach(function (value) {
              var option = document.createElement("option");
              option.value = value;
              list.appendChild(option);
                            });
          })
          .catch(function () {});
      }, 250);
    });
  });

  /* --------------------------------------------------------- المستثمر هو المالك */
  (function initInvestor() {
    var toggle = document.getElementById("f-investor_is_owner");
    if (!toggle) return;
    var investors = document.getElementById("f-investors");
    var owner = document.getElementById("f-owner");
    var fields = ["investor_doc_type", "investor_doc_number", "investor_doc_date",
                  "investor_lease_duration", "investor_lease_from", "investor_lease_to", "investor_doc_authority"];
    var sync = function () {
      var same = toggle.checked;
      if (same) {
        if (investors && !investors.value.trim() && owner) investors.value = owner.value;
        if (investors) investors.disabled = true;
        fields.forEach(function (name) {
          var el = document.getElementById("f-" + name);
          if (el) el.disabled = true;
        });
      } else {
        if (investors) investors.disabled = false;
        fields.forEach(function (name) {
          var el = document.getElementById("f-" + name);
          if (el) el.disabled = false;
        });
      }
    };
    toggle.addEventListener("change", sync);
    if (owner) owner.addEventListener("input", function () { if (toggle.checked && investors) investors.value = owner.value; });
    sync();
  })();

  /* --------------------------------------------------------- حالة السجل التجاري */
  (function initCommercial() {
    var status = document.getElementById("f-commercial_register_status");
    if (!status) return;
    var number = document.getElementById("f-commercial_register_number");
    var date = document.getElementById("f-commercial_register_date");
    var sync = function () {
      var registered = status.value === "مسجل" || status.value === "";
      if (number) number.disabled = !registered;
      if (date) date.disabled = !registered;
    };
    status.addEventListener("change", sync);
    sync();
  })();

  /* --------------------------------------------------------- حفظ صفحة التحرير */
  (function initEditPage() {
    var form = document.getElementById("edit-form");
    if (!form) return;
    var save = function () {
      var data = {};
      new FormData(form).forEach(function (value, key) { data[key] = value; });
      var buttons = [document.getElementById("save-edit-page"), document.getElementById("save-edit-page-bottom")].filter(Boolean);
      buttons.forEach(function (btn) { btn.disabled = true; });
      api("/api/stores/" + form.getAttribute("data-store-id") + "/edit", { body: data })
        .then(function (res) {
          toast(res.message || "تم حفظ التغييرات.");
          setTimeout(function () {
            window.location = "/stores/" + form.getAttribute("data-store-id");
          }, 800);
        })
        .catch(function (err) {
          toast(err.message, "error");
          buttons.forEach(function (btn) { btn.disabled = false; });
        });
    };
    [document.getElementById("save-edit-page"), document.getElementById("save-edit-page-bottom")].forEach(function (btn) {
      if (btn) btn.addEventListener("click", save);
    });
  })();

  /* --------------------------------------------------------- نافذة تعديل القيم */
  (function initValueModal() {
    var modal = document.getElementById("value-modal");
    if (!modal) return;
    var form = document.getElementById("value-form");
    document.querySelectorAll("[data-edit-value]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        document.getElementById("edit-value").value = btn.getAttribute("data-value") || "";
        document.getElementById("edit-label").value = btn.getAttribute("data-label") || "";
        document.getElementById("edit-sort").value = btn.getAttribute("data-sort") || "0";
        document.getElementById("edit-active").checked = btn.getAttribute("data-active") === "1";
        var key = modal.getAttribute("data-key") || "governorates";
        form.setAttribute("action", "/lists/" + encodeURIComponent(key) + "/" + btn.getAttribute("data-edit-value") + "/update");
        openModal("value-modal");
      });
    });
    var save = document.getElementById("save-value");
    if (save && form) save.addEventListener("click", function () { form.requestSubmit(); });
  })();

  /* --------------------------------------------------------- إعدادات htmx */
  document.body.addEventListener("htmx:configRequest", function (event) {
    event.detail.headers["X-CSRF-Token"] = CSRF;
  });
  document.body.addEventListener("htmx:responseError", function () {
    toast("تعذّر إكمال العملية.", "error");
  });
  document.body.addEventListener("htmx:afterSwap", function (event) {
    if (event.target.id === "attachments-panel") {
      var count = document.getElementById("attachments-count");
      var badge = document.getElementById("tab-count-attachments");
      if (count && badge) badge.textContent = count.textContent;
    }
    if (event.target.id === "legal-panel") {
      var legalCount = document.getElementById("legal-count");
      var legalBadge = document.getElementById("tab-count-legal");
      if (legalCount && legalBadge) legalBadge.textContent = legalCount.textContent;
    }
  });

  /* --------------------------------------------------------- اختصارات عامة */
  document.addEventListener("keydown", function (event) {
    if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey) {
      var tag = (document.activeElement && document.activeElement.tagName) || "";
      if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
        event.preventDefault();
        var cmdkBtn = document.querySelector("[data-cmdk-open]");
        if (cmdkBtn) cmdkBtn.click();
      }
    }
  });

  /* ------------------------------------------- أزرار الطباعة (متوافقة مع CSP) */
  var printBtn = document.querySelector("[data-print]");
  if (printBtn) printBtn.addEventListener("click", function () { window.print(); });
  var closeWinBtn = document.querySelector("[data-close-window]");
  if (closeWinBtn) closeWinBtn.addEventListener("click", function () { window.close(); });

  /* ------------------------------------------------ عدّاد أحرف الملاحظات */
  document.querySelectorAll("textarea[data-counter]").forEach(function (area) {
    var max = parseInt(area.getAttribute("data-counter"), 10) || 20000;
    var counter = document.createElement("span");
    counter.className = "char-counter";
    area.insertAdjacentElement("afterend", counter);
    var update = function () {
      var length = area.value.length;
      counter.textContent = length.toLocaleString("ar") + " / " + max.toLocaleString("ar") + " حرف";
      counter.classList.toggle("over", length > max);
    };
    area.addEventListener("input", update);
    update();
  });

  /* ------------------------------------------------ مقياس قوة كلمة المرور */
  document.querySelectorAll("input[data-strength]").forEach(function (input) {
    var meter = document.getElementById("strength-meter");
    var fill = document.getElementById("strength-fill");
    var label = document.getElementById("strength-label");
    if (!meter || !fill || !label) return;
    var score = function (value) {
      var points = 0;
      if (value.length >= 8) points += 1;
      if (value.length >= 12) points += 1;
      if (/[A-Za-z\u0600-\u06FF]/.test(value) && /\d/.test(value)) points += 1;
      if (/[^A-Za-z0-9\u0600-\u06FF]/.test(value)) points += 1;
      return Math.min(4, points);
    };
    var levels = [
      { cls: "s0", text: "ضعيفة جدًا" },
      { cls: "s1", text: "ضعيفة" },
      { cls: "s2", text: "متوسطة" },
      { cls: "s3", text: "جيدة" },
      { cls: "s4", text: "قوية" }
    ];
    input.addEventListener("input", function () {
      var value = input.value || "";
      if (!value) { meter.hidden = true; return; }
      meter.hidden = false;
      var index = score(value);
      fill.className = "strength-fill " + levels[index].cls;
      fill.style.width = (index * 25) + "%";
      label.textContent = levels[index].text;
    });
  });

  /* ------------------------------------------ تحذير مغادرة نموذج غير محفوظ */
  ["store-form", "edit-form"].forEach(function (formId) {
    var form = document.getElementById(formId);
    if (!form) return;
    var dirty = false;
    form.addEventListener("input", function () { dirty = true; });
    form.addEventListener("change", function () { dirty = true; });
    form.addEventListener("submit", function () { dirty = false; });
    window.addEventListener("beforeunload", function (event) {
      if (dirty) {
        event.preventDefault();
        event.returnValue = "";
      }
    });
  });

  /* ----------------------------------------------- خروج تلقائي بعد الخمول */
  (function initIdleLogout() {
    var meta = document.querySelector('meta[name="idle-logout"]');
    if (!meta) return;
    var minutes = parseInt(meta.getAttribute("content"), 10);
    if (!minutes || minutes < 1) return;
    var limit = minutes * 60 * 1000;
    var warnAt = limit - 120000; // تحذير قبل دقيقتين
    var lastActivity = Date.now();
    var warned = false;
    var reset = function () {
      lastActivity = Date.now();
      warned = false;
    };
    ["click", "keydown", "mousemove", "touchstart", "scroll"].forEach(function (name) {
      document.addEventListener(name, reset, { passive: true });
    });
    setInterval(function () {
      var idle = Date.now() - lastActivity;
      if (idle >= limit) {
        api("/logout", { method: "POST" })
          .catch(function () {})
          .then(function () { window.location.href = "/login"; });
      } else if (idle >= warnAt && !warned) {
        warned = true;
        var remaining = Math.max(1, Math.round((limit - idle) / 60000));
        toast("ستنتهي جلستك خلال " + remaining + " دقيقة بسبب عدم النشاط — حرّك الفأرة للمتابعة.", "error");
      }
    }, 30000);
  })();
})();
