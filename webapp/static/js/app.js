/* نظام سجل المتجر — تفاعلات الواجهة */
(function () {
  "use strict";

  var CSRF = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";

  /* ------------------------------------------------------------------ API */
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

  /* --------------------------------------------------------------- Toasts */
  function toast(message, kind) {
    var root = document.getElementById("toast-root");
    if (!root) return;
    var el = document.createElement("div");
    el.className = "toast " + (kind || "success");
    var icon = kind === "error" ? "#i-alert" : "#i-check";
    el.innerHTML = '<svg class="icon"><use href="' + icon + '"/></svg><span></span>';
    el.querySelector("span").textContent = message;
    root.appendChild(el);
    setTimeout(function () {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      el.style.transition = "opacity .25s, transform .25s";
      setTimeout(function () { el.remove(); }, 260);
    }, 4200);
  }

  /* -------------------------------------------------------------- Sidebar */
  document.querySelectorAll("[data-toggle-sidebar]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.body.classList.toggle("sidebar-open");
    });
  });
  document.addEventListener("click", function (event) {
    if (document.body.classList.contains("sidebar-open") && !event.target.closest("#sidebar")) {
      document.body.classList.remove("sidebar-open");
    }
  });

  /* --------------------------------------------------------------- Modals */
  function openModal(id) {
    var modal = document.getElementById(id);
    if (modal) modal.classList.add("open");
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
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      document.querySelectorAll(".modal-backdrop.open").forEach(function (b) { b.classList.remove("open"); });
    }
  });

  /* ----------------------------------------------------------------- Tabs */
  document.querySelectorAll("[data-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      document.querySelectorAll("[data-tab]").forEach(function (t) { t.classList.remove("active"); });
      document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); });
      tab.classList.add("active");
      var panel = document.getElementById("panel-" + tab.getAttribute("data-tab"));
      if (panel) panel.classList.add("active");
    });
  });

  /* ------------------------------------------------------- Store wizard */
  var wizard = document.getElementById("store-form");
  if (wizard) {
    var currentStep = 1;
    var panels = wizard.querySelectorAll(".wizard-panel");
    var indicators = wizard.querySelectorAll(".wizard-step-indicator");
    var nextBtn = document.getElementById("next-step");
    var prevBtn = document.getElementById("prev-step");
    var submitBtn = document.getElementById("submit-store");

    function showStep(n) {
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
    }

    function formObject() {
      var data = {};
      new FormData(wizard).forEach(function (value, key) { data[key] = value; });
      return data;
    }

    function renderCheck(check) {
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
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        if (currentStep === 1) {
          var number = wizard.querySelector('[name="store_number"]');
          var address = wizard.querySelector('[name="address"]');
          if (!number.value.trim()) { toast("رقم المتجر إلزامي.", "error"); number.focus(); return; }
          if (!address.value.trim()) { toast("العنوان إلزامي.", "error"); address.focus(); return; }
          var payload = formObject();
          api("/api/stores/duplicate-check", { body: payload }).then(function (data) {
            renderCheck(data.check);
            var check = data.check;
            if (check.exact_number || check.exact_fingerprint) return;
            if (check.partial_matches && check.partial_matches.length) {
              var override = document.getElementById("override_reason");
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

  /* ------------------------------------------------------ Store actions */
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

  /* ------------------------------------------------------ Employees */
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

  /* ------------------------------------------------------ Corrections */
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

  /* ------------------------------------------------------ Upload label */
  var fileInput = document.getElementById("import-file");
  if (fileInput) {
    fileInput.addEventListener("change", function () {
      var zone = fileInput.closest(".dropzone");
      var strong = zone ? zone.querySelector("strong") : null;
      if (strong) strong.textContent = fileInput.files.length ? fileInput.files[0].name : "اختر ملف Excel";
    });
  }
})();
