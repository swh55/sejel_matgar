# دليل المساهمة — نظام سجل المتجر

شكرًا لاهتمامك بتطوير النظام. هذا الدليل يشرح الإعداد والتشغيل ومعايير الكود.

## الإعداد الأولي

```bash
# استنساخ المستودع
git clone https://github.com/swh55/sejel_matgar.git
cd sejel_matgar

# بيئة افتراضية (Python 3.11 أو أحدث)
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# التبعيات
pip install -r requirements.txt
pip install -e ".[dev]"   # أدوات التطوير: pytest وpytest-cov وruff
```

## التشغيل والاختبار

```bash
# قاعدة بيانات تجريبية (4 موظفين + 3 متاجر)
python scripts/seed_demo.py --db database/sejel.db

# تشغيل الخادم
python scripts/run_server.py --db database/sejel.db --port 5000

# الاختبارات (يجب أن تنجح كاملة قبل أي دمج)
python -m pytest tests/ -q

# فحص جودة الكود
ruff check common webapp installer scripts tests
```

## معايير الكود

- **اللغة**: التعليقات ورسائل المستخدم ووثائق السلاسل بالعربية الفصحى المبسطة؛ أسماء المتغيرات والدوال بالإنجليزية.
- **الأنماط**: التزم بمخرجات `ruff` (الإعدادات في `pyproject.toml`) — لا يُقبل كود فيه أخطاء فحص.
- **البنية**: منطق الأعمال في `common/`، وواجهات الويب في `webapp/views/`، وكل نقطة نهاية جديدة تحتاج اختبارًا في `tests/`.
- **الأمان**: أي نقطة نهاية جديدة يجب أن تحمل `@login_required` أو `@permission_required` المناسب، وأي نموذج POST يتحقق تلقائيًا من CSRF.
- **العربية وRTL**: كل عنصر واجهة جديد يجب أن يظهر صحيحًا في الاتجاه من اليمين إلى اليسار وفي الوضعين الفاتح والليلي.
- **قاعدة البيانات**: لا حذف نهائي للمتاجر ولا تعديل لحقول الهوية خارج مسار التصحيح — هذه قيود داخلية في المخطط نفسه.
- **الترحيل**: أي تغيير على المخطط يمر عبر `common/migrations.py` ويجب أن يكون آمنًا للتكرار على قواعد قديمة.

## خطوات تقديم تغيير

1. أنشئ فرعًا من `main` باسم وصفي.
2. نفّذ التغيير مع اختبارات مناسبة.
3. تأكد من نجاح `pytest` و`ruff` محليًا.
4. افتح طلب دمج واملأ [قالب طلب الدمج](.github/PULL_REQUEST_TEMPLATE.md).
5. تمر فحوصات CI (lint + اختبارات على 3 إصدارات Python) قبل الدمج.

## الإبلاغ عن مشكلة أمنية

راجع [docs/SECURITY.md](docs/SECURITY.md) — لا تفتح بلاغًا أمنيًا علنيًا.
