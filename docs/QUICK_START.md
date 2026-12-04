# التشغيل السريع من المصدر

للمطورين أو لمن يفضّل تشغيل النظام دون ملف EXE.

## المتطلبات

- Python 3.11 أو أحدث.
- متصفح حديث.

## الخطوات

```bash
# 1) تثبيت المكتبات
pip install -r requirements.txt

# 2) إنشاء قاعدة بيانات جديدة مع حساب مدير
python scripts/create_admin.py --db database/sejel.db --username manager --password "Manager@123"

# أو بيانات تجريبية جاهزة (4 موظفين + 3 متاجر)
python scripts/seed_demo.py --db database/sejel.db

# 3) تشغيل الخادم
python scripts/run_server.py --db database/sejel.db --port 5000
```

افتح في المتصفح:

- على نفس الجهاز: `http://127.0.0.1:5000/`
- من جهاز آخر على الشبكة: `http://<عنوان-الجهاز>:5000/`

## بيانات التجربة

| اسم المستخدم | كلمة المرور | الدور |
|---|---|---|
| manager | Manager@123 | مدير |
| supervisor | Supervisor@123 | مشرف |
| entry | Entry@123 | موظف إدخال |
| viewer | Viewer@123 | مطالعة فقط |

> حسابات التجربة للتدريب فقط — غيّر كلمات المرور أو عطّلها قبل الاستخدام الفعلي.

## أوامر مفيدة

```bash
# نسخة احتياطية
python scripts/backup_sqlite.py --db database/sejel.db --out backups

# استعادة نسخة
python scripts/restore_backup.py --db database/sejel.db --from backups/sejel_xxx.db

# تشغيل الاختبارات
python -m pytest tests/ -q
```

## ملاحظة

التشغيل من المصدر يخزّن الإعدادات في `database/webapp_config.json`، وملف قاعدة البيانات الافتراضي `database/sejel.db`. لا تُرفع هذه الملفات إلى المستودع (مستبعدة في `.gitignore`).
