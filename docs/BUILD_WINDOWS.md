# بناء ملفات EXE لـ Windows

## الطريقة الأساسية: البناء التلقائي عبر GitHub (بدون تدخل منك)

المشروع مهيّأ بحيث تبني GitHub ملفات `EXE` **تلقائيًا** عند كل دفعة إلى الفرع `main`، وعند نشر وسم `v*` تنشئ **Release** يحتوي الملفات الجاهزة للتحميل. لا تحتاج إلى تثبيت Python أو PyInstaller أو تشغيل أي أمر بناء.

### كيف تحصل على الملف الجاهز؟

1. افتح المستودع على GitHub: `https://github.com/swh55/sejel_matgar`.
2. من تبويب **Actions** اختر سير العمل **Build Windows EXE**.
3. افتح آخر عملية ناجحة (علامة خضراء) ثم انزل إلى قسم **Artifacts**.
4. حمّل الملف المطلوب:
   - `SejelAdmin-windows-x64.zip` — تطبيق الإدارة (للمدير).
   - `SejelUser-windows-x64.zip` — تطبيق المستخدمين (للموظفين).
5. فكّ ضغط الملف في أي مجلد على جهاز الموظف، ثم شغّل:
   - `SejelAdmin\SejelAdmin.exe` للتطبيق الإدارة.
   - `SejelUser\SejelUser.exe` لتطبيق المستخدمين.

> يمكنك أيضًا تشغيل البناء يدويًا في أي وقت: تبويب **Actions** ← **Build Windows EXE** ← زر **Run workflow**.

> لعرض آخر نسخة موسومة جاهزة للتحميل، افتح تبويب **Releases** — ستجد ملفي الـ ZIP مرفقين مع ملف `SHA256SUMS.txt` للتحقق من سلامة التنزيل.

### متى يُعاد البناء؟

- عند كل دفعة إلى `main` (تظهر النتائج في **Artifacts** لمدة 30 يومًا).
- عند دفع وسم مثل `v1.0.1` (تنشأ **Release** جديدة بالملفات).

## التحقق من سلامة الملف

بعد تنزيل أي ملف `ZIP` يمكنك التأكد من مطابقته لبصمة الإصدار:

```powershell
Get-FileHash .\SejelAdmin-windows-x64.zip -Algorithm SHA256
```

وقارنها بالقيمة الموجودة في `SHA256SUMS.txt` داخل صفحة الإصدار.

## ملاحظات التشغيل على جهاز الموظف

1. شغّل التطبيق، وفي شاشة الدخول اضغط **«اختيار ملف قاعدة البيانات»** واختر الملف المشترك (مثال `\\SERVER\sejel\sejel.db`).
2. اضغط **«فحص قاعدة البيانات»** للتأكد ثم سجّل الدخول.
3. يُحفظ المسار تلقائيًا في `‎%APPDATA%\SejelMatgar` ولا يُطلب مرة أخرى.
4. إن ظهرت رسالة Windows SmartScreen فاضغط **«تشغيل على أي حال»** — هذا متوقع لأن الملف الداخلي غير موقّع بشهادة رقمية.
5. إذا ظهر تحذير من مضاد الفيروسات فأضف استثناءً لمجلد البرنامج.

## البناء اليدوي (اختياري — للتطوير فقط)

على جهاز Windows مثبت عليه Python 3.11+:

```powershell
cd C:\sejel_matgar
pip install -r requirements-build.txt
scripts\build_admin.bat   # ينتج dist\SejelAdmin\SejelAdmin.exe
scripts\build_user.bat    # ينتج dist\SejelUser\SejelUser.exe
```

أو يدويًا:

```powershell
python -m PyInstaller --noconfirm --clean --windowed --name SejelAdmin --add-data "database;database" --paths . --collect-all argon2-cffi admin_app\main.py
python -m PyInstaller --noconfirm --clean --windowed --name SejelUser --add-data "database;database" --paths . --collect-all argon2-cffi user_app\main.py
```

- انقل **المجلد كاملًا** (`dist\SejelAdmin` أو `dist\SejelUser`) إلى جهاز الموظف — لا تنقل ملف `exe` وحده لأنه يحتاج المكتبات المجاورة.
- الخطوط: يستخدم النظام خط Segoe UI الموجود في Windows ويدعم العربية — لا حاجة لتثبيت خطوط.
- البنية الجاهزة (ملفات SQL) مضمّنة داخل ملف EXE تلقائيًا.
