# بناء وتشغيل عميل سطح المكتب على Windows

العميل تطبيق Python يعتمد PySide6 (Qt Widgets) ويوفر واجهة عربية RTL كاملة. لا يفتح المتصفح، ولا يتصل بقاعدة البيانات مباشرة.

## 1. التشغيل من المصدر (للتطوير)

على جهاز التطوير:

```powershell
cd C:\sejel
py -m venv .venv-client
.venv-client\Scripts\Activate.ps1
pip install -r requirements-client.txt
python client\main.py
```

عند أول تشغيل يُنشأ ملف الإعدادات:

```
client\config\client_config.json
```

عدّل عنوان الخادم:

```json
{
  "server_url": "http://192.168.1.50:8000",
  "device_name": "PC-REGISTRY-01",
  "timeout_seconds": 20,
  "verify_ssl": true
}
```

- `server_url`: عنوان الخادم على الشبكة المحلية.
- `device_name`: اسم الجهاز يظهر في سجلات الخادم.
- `verify_ssl`: اجعله `false` فقط عند استخدام شهادة self-signed لم تُثبّت على الجهاز.

يمكن تغيير عنوان الخادم من شاشة الدخول أيضًا، ويُحفظ محليًا.

## 2. متطلبات العرض والخطوط

- الخط الافتراضي: Segoe UI الموجود في Windows ويدعم العربية.
- الاتجاه RTL مطبق على التطبيق والجداول والنماذج.
- الدقة المقترحة: 1366×768 أو أعلى.
- لا يحتاج العميل إلى متصفح أو خادم ويب محلي.

## 3. البناء بـ PyInstaller

على جهاز بناء Windows (يفضل نظيف):

```powershell
cd C:\sejel
py -m venv .venv-build
.venv-build\Scripts\Activate.ps1
pip install -r requirements-client.txt pyinstaller
.\scripts\build_client.bat
```

أو يدويًا:

```powershell
python -m PyInstaller --noconfirm --windowed --name SejelMatgar ^
  --add-data "client\config\client_config.json.example;client\config" ^
  client\main.py
```

الناتج:

```
dist\SejelMatgar\SejelMatgar.exe
```

انقل مجلد `dist\SejelMatgar` كاملًا إلى أجهزة الموظفين، ولا تنقل ملف `exe` وحده لأنه يحتاج مكتبات Qt المجاورة.

## 4. إعداد العميل بعد التثبيت

1. شغّل `SejelMatgar.exe`.
2. أدخل عنوان الخادم في شاشة الدخول، مثل `http://192.168.1.50:8000`.
3. اضغط **اختبار الاتصال** ثم سجّل الدخول.
4. عند تشغيل النسخة المبنية يُحفظ الإعداد في `%APPDATA%\SejelMatgar\client_config.json`، أما عند التشغيل من المصدر فيُحفظ في `client\config\client_config.json`.

## 5. ملاحظات البناء

- استخدم `--windowed` لإخفاء نافذة الطرفية.
- قد تصدر تحذيرات من Windows Defender SmartScreen لأن الملف غير موقّع؛ هذا متوقع لبرنامج داخلي.
- لا تضمّن ملف `client_config.json` الحقيقي في التوزيع؛ استخدم الملف المثالي فقط.
- إذا ظهرت مشكلة خطوط عربية، ثبّت خط Noto Sans Arabic أو تأكد من عدم حذف خطوط Windows.
- يجب البناء على Windows لإنتاج `exe`؛ PyInstaller لا يبني تنفيذيًا لويندوز من Linux.

## 6. اختبار سريع بعد البناء

- افتح التطبيق على جهاز موظف واتصل بالخادم.
- سجّل الدخول بحساب تجريبي.
- ابحث عن متجر رقم 1007.
- افتح صفحة المتجر واطبع صحيفة PDF.
- تأكد أن أزرار الحذف غير موجودة في أي شاشة.
