# یادداشت مرحلهٔ دوم: Validity Engine

این مرحله با تکیه بر کدهای قبلی پروژه (`reuse_validity.py`، `plan_space.py` و `validity_aware_neighbors.py`) پیاده‌سازی شده است.

**انجام‌شده:** Checker مستقل از GidNET/CaQR/DQCC؛ نمایش مشترک `ReusePlan`؛ ماتریس مجازبودن Reuse Boundary؛ بررسی Incremental Cycle با Bitset؛ دو Operator اصلی `suffix_swap` و `chain_transfer`؛ کنترل Width و عضوهای فعال؛ حذف تکراری‌ها؛ Full Checker اجباری برای هر همسایهٔ عبورکرده از فیلتر؛ تست‌های گراف مصنوعی و تطبیق با بازنویسی مستقیم Operatorها.

**تفاوت با پایلوت قدیم:** در پایلوت قدیم `verify_survivors` اختیاری بود. در این نسخه تمام همسایه‌هایی که وارد مرحلهٔ بعدی (Search) می‌شوند، الزاماً از Full Checker عبور کرده‌اند. ماتریس فقط فیلتر اولیه است و برای بررسی چرخهٔ سراسری کافی نیست.

**محدودیت مهم:** این Checker فقط اعتبار **استاتیک ساختاری** را برای دامنهٔ پشتیبانی‌شده بررسی می‌کند و به‌تنهایی صحت معادل‌بودن مدار دینامیک تولیدشده را اثبات نمی‌کند. برای GidNET/CaQR/DQCC باید Original Circuit و شناسه‌های Original Logical Qubit را به پروژه داد؛ Adapterها در مرحله‌های بعد اضافه می‌شوند.

**وضعیت تست:** تست‌های بدون Qiskit روی این محیط اجرا می‌شوند؛ Qiskit نصب نیست و تست‌های QASM واقعی Skip می‌شوند. پیش از اعلام اعتبار روی مجموعهٔ بنچمارک‌ها، در محیط Qiskit 0.45.3 باید تست‌های QASM و Semantic Compilation اجرا شوند. نتایج تاریخی ۵۰ Plan و ۸۶۴۲ Mutation دوباره در این محیط اجرا نشده‌اند.

**مرحلهٔ بعد:** Search Engine روی خروجی همین `ValidityAwareEngine`، بدون استفاده از دادهٔ Routing برای تصمیم‌گیری در Search. پس از آن Adapterها، Router و Final Guard.
