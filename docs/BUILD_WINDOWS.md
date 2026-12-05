# بناء ملف EXE لـ Windows

## الطريقة الأساسية: البناء التلقائي عبر GitHub

يبني GitHub ملف `SejelMatgar.exe` **تلقائيًا** عند كل دفعة إلى الفرع `main`، وينشر نسخة **Release** عند دفع وسم `v*`. لا تحتاج إلى تثبيت Python أو PyInstaller أو تشغيل أي أمر بناء.

### الحصول على الملف الجاهز

1. افتح تبويب **Actions** في المستودع.
2. اختر سير العمل **Build Windows EXE**.
3. افتح آخر عملية ناجحة (علامة خضراء) ثم قسم **Artifacts**.
4. حمّل `SejelMatgar-windows-x64.zip`، وفكّ ضغطه، ثم شغّل `SejelMatgar\SejelMatgar.exe`.

أو من تبويب **Releases** نزّل آخر إصدار موسوم. يُرفق ملف `SHA256SUMS.txt` للتحقق من سلامة التنزيل:

```powershell
Get-FileHash .\SejelMatgar-windows-x64.zip -Algorithm SHA256
```

### ماذا يتحقق سير العمل؟

- تثبيت المكتبات وبناء الملف التنفيذي بـ PyInstaller على Windows.
- اختبار بدء تشغيل حقيقي (`--smoke`): تحميل تطبيق Flask وفتح صفحة الدخول وتهيئة واجهة Tk.
- ضغط المجلد كاملًا ورفعه كـ Artifact.
- عند الوسم: إنشاء Release مع الملف المضغوط وبصمة SHA-256.

## البناء اليدوي (للتطوير)

على جهاز Windows مثبت عليه Python 3.11+:

```powershell
cd C:\sejel_matgar
pip install -r requirements-build.txt
scripts\build_installer.bat
```

أو يدويًا:

```powershell
python -m PyInstaller --noconfirm --clean --windowed --name SejelMatgar `
  --add-data "webapp/templates;webapp/templates" `
  --add-data "webapp/static;webapp/static" `
  --add-data "database;database" `
  --paths . --collect-all argon2-cffi `
  installer\main.py
```

- الناتج: `dist\SejelMatgar\SejelMatgar.exe` مع مجلد `_internal` الذي يحتوي المكتبات والقوالب والخطوط.
- انقل **المجلد كاملًا** إلى جهاز المستخدم — لا يكفي ملف `exe` وحده.
- ملفات SQL (المخطط والمشغّلات والفهارس) مضمّنة داخل البنية.
- الخطوط العربية (IBM Plex Sans Arabic وNoto Kufi Arabic وNoto Naskh Arabic) مضمّنة داخل البنية، فلا يحتاج النظام إلى تثبيت خطوط.

## ملاحظات التوزيع

- الملف غير موقّع بشهادة رقمية، لذا قد يظهر تنبيه SmartScreen — اضغط «تشغيل على أي حال».
- قد يظهر تحذير من مضاد الفيروسات؛ أضف استثناءً لمجلد البرنامج.
- حجم الملف المضغوط نحو 20–30 ميجابايت، ويحتاج مساحة أكبر بعد فك الضغط.
