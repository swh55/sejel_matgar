# تهيئة قاعدة البيانات

الترتيب الإلزامي للتنفيذ على قاعدة جديدة:

1. `schema.sql` — إنشاء الجداول.
2. `indexes.sql` — الفهارس والقيود الفريدة.
3. `triggers.sql` — حماية الحذف وتعديل الهوية وسجلات append-only.
4. `seed.sql` — بيانات تجريبية اختيارية (4 موظفين + 3 متاجر).

مثال:

```bash
sqlite3 database/sejel.db < database/schema.sql
sqlite3 database/sejel.db < database/indexes.sql
sqlite3 database/sejel.db < database/triggers.sql
sqlite3 database/sejel.db < database/seed.sql
```

أو دع الخادم ينشئ المخطط تلقائيًا عند الإقلاع:

```bash
python -m uvicorn server.app.main:app --host 0.0.0.0 --port 8000
```

> لا تعدّل `schema.sql` على قاعدة قائمة يدويًا. أي تغيير مستقبلي يجب أن يكون عبر ملف ترحيل جديد بنسخة واضحة، مع نسخة احتياطية قبل التنفيذ.

## قاعدة بيانات جديدة بدون بيانات تجريبية

```bash
python scripts/create_admin.py
```

ينشئ حساب مدير واحدًا فقط، مع إلزام تغيير كلمة المرور عند أول دخول.
