/* تهيئة المظهر (فاتح/ليلي) قبل الرسم — ملف خارجي ليتوافق مع CSP بلا unsafe-inline */
(function () {
  "use strict";
  try {
    var t = localStorage.getItem("sejel-theme");
    if (t === "dark" || t === "light") {
      document.documentElement.setAttribute("data-theme", t);
    }
  } catch (e) {}
})();
