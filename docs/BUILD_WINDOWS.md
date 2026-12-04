# بناء ملفات EXE لـ Windows

لتحويل التطبيقين إلى ملفين تنفيذيين يعملان على أجهزة الموظفين **بدون تثبيت Python**.

## 1. جهاز البناء

على جهاز Windows مثبت عليه Python 3.11+:

```powershell
cd C:\sejel_matgar
pip install -r requirements.txt pyinstaller
```

## 2. البناء

```powershell
scripts\build_admin.bat   # ينتج dist\SejelAdmin\SejelAdmin.exe
scripts\build_user.bat    # ينتج dist\SejelUser\SejelUser.exe
```

أو يدويًا:

```powershell
python -m PyInstaller --noconfirm --windowed --name SejelAdmin --add-data "database;database" --paths . admin_app\main.py
python -m PyInstaller --noconfirm --windowed --name SejelUser --add-data "database;database" --paths . user_app\main.py
```

## 3. التوزيع

- انقل **المجلد كاملًا** (`dist\SejelAdmin` أو `dist\SejelUser`) إلى جهاز الموظف — لا تنقل ملف `exe` وحده لأنه يحتاج المكتبات المجاورة.
- كلمة مرور Windows Defender الذكية (SmartScreen) قد تظهر لأن الملف غير موقّع — اضغط «تشغيل على أي حال»، وهذا متوقع لبرنامج داخلي.

## 4. بعد التثبيت على جهاز الموظف

1. شغّل التطبيق.
2. في شاشة الدخول اضغط **«اختيار ملف قاعدة البيانات»** واختر الملف المشترك (مثال `\\SERVER\sejel\sejel.db`).
3. اضغط **«فحص قاعدة البيانات»** للتأكد ثم سجّل الدخول.

يُحفظ المسار تلقائيًا في `‎%APPDATA%\SejelMatgar` ولا يُطلب مرة أخرى.

## 5. ملاحظات

- الخطوط: يستخدم النظام خط Segoe UI الموجود في Windows ويدعم العربية — لا حاجة لتثبيت خطوط.
- البنية الجاهزة (ملفات SQL) مضمّنة داخل ملف EXE تلقائيًا.
- إذا ظهرت رسالة أمان من مضاد الفيروسات فأضف استثناءً لمجلد البرنامج.
- عند إصدار نسخة جديدة: أعد البناء وانسخ المجلد الجديد مكان القديم.
