# تثبيت الخادم المركزي على Windows 11

يشرح هذا الدليل تثبيت الخادم على جهاز Windows 11 داخل الشبكة المحلية، وتشغيله كخدمة مستمرة، وجدولة النسخ الاحتياطي.

## المتطلبات

- Windows 11 (64-bit) على جهاز الخادم.
- Python 3.11 أو أحدث.
- صلاحيات مسؤول لتثبيت Python وفتح منفذ في جدار الحماية وإنشاء المهام المجدولة.
- مساحة قرص كافية لقاعدة البيانات والنسخ الاحتياطية.

## 1. تثبيت Python

1. نزّل Python من `https://www.python.org/downloads/windows/`.
2. عند التثبيت فعّل خيار **Add python.exe to PATH**.
3. تحقق من PowerShell:

```powershell
py --version
```

## 2. تجهيز مجلد المشروع

```powershell
mkdir C:\sejel
# انسخ محتويات المستودع إلى C:\sejel
cd C:\sejel
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-server.txt
```

إذا منع PowerShell تشغيل سكربتات التنشيط:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 3. إعداد ملف البيئة

```powershell
Copy-Item .env.example .env
notepad .env
```

عدّل القيم التالية:

- `SEJEL_DB_PATH=database/sejel.db` (أو مسار محلي آخر على الخادم).
- `SEJEL_SECRET_KEY` إلى قيمة عشوائية طويلة. لتوليدها:

```powershell
python -c "import secrets; print(secrets.token_hex(48))"
```

- `SEJEL_HOST=0.0.0.0` و`SEJEL_PORT=8000`.
- `SEJEL_REGISTRY_NAME=أمانة السجل التجاري بحلب`.

> لا تضع قاعدة البيانات على مشاركة شبكية أو على قرص شبكي. يجب أن تبقى محلية على الخادم.

## 4. إنشاء حساب المدير وتهيئة قاعدة البيانات

```powershell
python scripts\create_admin.py --username admin --full-name "مدير النظام"
```

سيطبع السكربت كلمة مرور مؤقتة. احفظها، وستُطلب تغييرها عند أول دخول.

لتهيئة بيانات تجريبية للتدريب فقط:

```powershell
python scripts\seed_demo.py
```

## 5. تشغيل الخادم يدويًا والتحقق

```powershell
.\scripts\run_server.bat
```

افتح المتصفح على الخادم:

```
http://127.0.0.1:8000/api/health
```

يجب أن ترى:

```json
{"status":"ok","wal_mode":true,"registry":{"id":1,"name":"أمانة السجل التجاري بحلب"}}
```

## 6. فتح المنفذ في جدار الحماية

من PowerShell كمسؤول:

```powershell
New-NetFirewallRule -DisplayName "Sejel Matgar Server" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

تحقق من عنوان IP المحلي للخادم:

```powershell
ipconfig
```

استخدم هذا العنوان في إعدادات العميل، مثل `http://192.168.1.50:8000`.

## 7. تشغيل الخادم كخدمة مستمرة

### الخيار أ: NSSM (موصى به)

1. نزّل NSSM من `https://nssm.cc/download` واستخرجه إلى `C:\nssm`.
2. من PowerShell كمسؤول:

```powershell
C:\nssm\nssm.exe install SejelMatgar "C:\sejel\.venv\Scripts\python.exe" "-m uvicorn server.app.main:app --host 0.0.0.0 --port 8000"
C:\nssm\nssm.exe set SejelMatgar AppDirectory C:\sejel
C:\nssm\nssm.exe set SejelMatgar AppStdout C:\sejel\logs\server.log
C:\nssm\nssm.exe set SejelMatgar AppStderr C:\sejel\logs\error.log
C:\nssm\nssm.exe set SejelMatgar Start SERVICE_AUTO_START
C:\nssm\nssm.exe start SejelMatgar
```

أنشئ مجلد `C:\sejel\logs` أولًا.

### الخيار ب: Task Scheduler

1. افتح **Task Scheduler** واختر **Create Task**.
2. الاسم: `Sejel Matgar Server`.
3. **Triggers** → **At startup**.
4. **Actions** → **Start a program**:
   - Program: `C:\sejel\.venv\Scripts\python.exe`
   - Arguments: `-m uvicorn server.app.main:app --host 0.0.0.0 --port 8000`
   - Start in: `C:\sejel`
5. فعّل **Run whether user is logged on or not** و**Run with highest privileges**.
6. أعد التشغيل أو شغّل المهمة يدويًا، ثم تحقق من `/api/health`.

## 8. جدولة نسخة احتياطية يومية

```powershell
mkdir C:\sejel\backups
```

في **Task Scheduler** أنشئ مهمة:

- **Trigger**: Daily at 02:00.
- **Action**: `C:\sejel\.venv\Scripts\python.exe`
- **Arguments**: `C:\sejel\scripts\backup_sqlite.py --db C:\sejel\database\sejel.db --backup-dir C:\sejel\backups --retention-days 30`
- **Start in**: `C:\sejel`

يمكن تشغيل النسخ والخادم معًا لأن السكربت يستخدم SQLite Backup API الآمن.

## 9. الاستعادة

1. أوقف الخادم (NSSM: `nssm stop SejelMatgar`).
2. شغّل:

```powershell
python scripts\restore_backup.py C:\sejel\backups\sejel_20260101_020000.db --db C:\sejel\database\sejel.db --force
```

3. أعد تشغيل الخادم.

## 10. تفعيل TLS اختياريًا

داخل شبكة LAN موثوقة يمكن استخدام HTTP. لتفعيل TLS بشهادة self-signed:

```powershell
openssl req -x509 -newkey rsa:2048 -keyout key.pem -out cert.pem -days 365 -nodes -subj "/CN=sejel.local"
```

ثم شغّل:

```powershell
.venv\Scripts\python -m uvicorn server.app.main:app --host 0.0.0.0 --port 8000 --ssl-keyfile key.pem --ssl-certfile cert.pem
```

وفي العميل استخدم `https://...` واضبط `verify_ssl` إلى `false` أو ثبّت الشهادة على أجهزة الموظفين.

## 11. التحقق النهائي

- `http://IP-الخادم:8000/api/health` يعيد `wal_mode: true`.
- تسجيل الدخول من عميل على جهاز آخر بنجاح.
- إنشاء متجر ثم التأكد من ظهوره في البحث.
- محاولة حذف متجر عبر API تُرفض وتُسجَّل.
- النسخة الاحتياطية تُنشأ في `backups`.
- جدار الحماية يسمح بالمنفذ 8000 لأجهزة الشبكة فقط.

## ملاحظات

- لا تثبّت قاعدة بيانات خارجية؛ النظام يعتمد SQLite فقط.
- لا تشارك مجلد قاعدة البيانات على الشبكة.
- حدّث Windows Defender/التحديثات الأمنية بانتظام.
- احتفظ بنسخة من `.env` ومفتاح `SEJEL_SECRET_KEY` في مكان آمن؛ فقدان المفتاح يُبطل كل الجلسات الحالية فقط، ولا يشفّر البيانات.
