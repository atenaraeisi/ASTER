# Ridge Compatibility Audit — نتایج بررسی وزن‌ها و ویژگی‌ها

**هدف:** تشخیص اینکه آیا Ridge آموزش‌دیده در پژوهش قبلی، بدون تغییر در ورودی‌های آن، می‌تواند در پروژه مستقل `qubit-reuse-repair` استفاده شود. این فایل نتیجهٔ بررسی است، نه تأیید عملکرد مدل روی CaQR/DQCC.

## نتیجهٔ اصلی

- **سازگاری شکلی برقرار است:** هر ۳۰ فایل `adaptive_ridge_models` در شاخه `experiments` دارای ۲۵ نام ویژگی، ۲۵ وزن، ۲۵ میانگین و ۲۵ انحراف معیار مثبت‌اند و هیچ مدل LOCO شامل مدار held-out در فهرست Training خود نیست (۱۵ مدل SWAP و ۱۵ مدل Depth).
- **۲۳ ویژگی مشترک:** ۲۳ نام اول checkpointها و `LEGACY_RIDGE_COLUMNS` پروژه جدید برابر است. کاربر قبلاً روی ۴ Plan و ۲۵ ویژگی ساختاری اجرای `verify_legacy_features.py` با ۰ اختلاف ثبت کرده است. دو ویژگی دیگری که در checkpoint وجود دارند عبارت‌اند از `logical_depth` و `norm_depth`، نه `extra_internal_2q_frac` و `extra_cross_2q`.
- **فرمول Ridge سازگار است:** مدل روی `delta = z(candidate) - z(original)` کار می‌کند، سپس `((delta - feature_mean) / feature_sd) @ weights + target_mean` را محاسبه می‌کند. `RidgeDeltaScorer` موجود همین فرمول را اجرا می‌کند.
- **اما استانداردسازی در دامنه تاریخی در دو مدار کاملاً یکسان نیست.** روی ۱٬۲۶۷ Plan / ۱۵ مدار / ۲۳ ویژگی مشترک، استانداردسازی جدید مبتنی بر `FrozenFeatureNormalizer.fit()` در مقایسه با `pandas.mean() / pandas.std(ddof=0)` قدیمی، ۷۷۹ مقدار با اختلاف بیشتر از `1e-9` دارد؛ بیشینهٔ اختلاف در مقدار استانداردشده برابر ۲٫۰۹۶۴ است. منبع اختلاف، ویژگی‌های *تقریباً ثابت* با SD حدود `1e-16` تا `1e-14` است؛ نه لزوماً اشتباه در تعریف ۲۳ Feature. مدارهای اثرپذیرفته `cnt3-5_179.qasm` و `cnt3-5_180.qasm` هستند. این یک موضوع حساسیت عددی است و برای بازتولید تاریخی باید آمار دقیق قدیمی را Freeze کرد.
- **دو ویژگی وابسته به کامپایل بررسی نشده‌اند:** کد قبلی از GidNET compiler + `normalize_active_reset` تاریخی استفاده می‌کرد؛ کد جدید از `StaticPlanMaterializer` و مسیر متفاوتی استفاده می‌کند. بنابراین برابری `logical_depth` و `norm_depth` برقرار یا آزموده‌شده فرض نمی‌شود.
- **نرمال‌سازی دو مرحله‌ای است:** `feature_mean` و `feature_sd` داخل checkpoint، آمار روی **اختلاف ویژگی‌های استانداردشدهٔ Training** هستند؛ آن‌ها آمار استانداردسازی خام Planهای همان مدار نیستند. برای بازتولید تاریخی، `z()` باید با یک کاتالوگ کامل و ثابت هر مدار (`exp4d_features_all.csv` + `exp4c1_all/features.csv`) ساخته شود، نه با دو Plan نمونه. همین علت اهمیت Freeze کردن Reference Pool است.
- **محدودهٔ کاربرد وزن‌ها:** مدل‌های `adaptive_ridge_models` از نوع LOCO مخصوص ۱۵ مدار تاریخی‌اند و *مدل عمومی* برای CaQR و DQCC نیستند. همچنین چهار JSON جدید `ml_ridge_multistep25_v1/*TRAIN_ONLY.json` همان ترتیب ۲۵ Feature را دارند، اما دارای schema متفاوت (`intercept`, `raw_feature_order`, `feature_names`) هستند و هنوز ارزیابی مستقل Final Test را ندارند.

### تصمیم پژوهشی

**می‌توان کد inference، فرمول مدل و ۲۳ تعریف ویژگی را همین حالا استفاده کرد، اما انتقال مستقیم وزن‌های قدیمی به نسخه نهایی CaQR/DQCC تأیید نمی‌شود.** وزن‌های قدیمی به‌عنوان *Historical Replication Baseline* حفظ شوند. پس از تثبیت کامپایلر جدید، استخراج ویژگی و Reference Pool، باید Ridge جدید برای SWAP و Depth به‌صورت جداگانه آموزش و روی مدارهای مستقل اعتبارسنجی شود. در طول Search هیچ نتیجه Routing نباید وارد Feature/Score شود.

## ابزار Audit اضافه‌شده

فایل `scripts/audit_ridge_compatibility.py` بدون Routing و بدون آموزش مدل:

1. JSONهای LOCO تاریخی و JSONهای ۱-گام/چندگام جدید را از نظر Schema و ابعاد ورودی بررسی می‌کند.
2. `exp4d_features_all.csv` قدیمی را می‌خواند و میزان اختلاف Standardization با نرمال‌ساز جدید را گزارش می‌کند.
3. با دریافت `exp4c1_all/features.csv` آمار `mean/std` هر مدار را دقیقاً با روش Pandas قدیمی استخراج می‌کند (`--emit-reference-stats`). **این داده‌ها صرفاً برای بازتولید تاریخی‌اند؛ به معنای سازگاری Materializer جدید نیستند.**
4. خروجی JSON گزارش می‌دهد؛ `model_reuse_approved` عمداً `false` باقی می‌ماند تا تأیید درستی مدل بدون آزمون کامپایل و Validation ایجاد نشود.

## دستورهای PowerShell (در ریشهٔ پروژه)

در محیط `caqr-qiskit045-env`، اگر GitHub از سیستم خودتان قابل دریافت است:

```powershell
$raw = 'https://raw.githubusercontent.com/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/experiments'
New-Item -ItemType Directory -Force legacy_data, legacy_models, legacy_multistep | Out-Null
curl.exe -L "$raw/exp4d_features_all.csv" -o legacy_data/exp4d_features_all.csv
curl.exe -L "$raw/exp4c1_all/features.csv" -o legacy_data/exp4c1_features.csv

$api1 = 'https://api.github.com/repos/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/contents/adaptive_ridge_models?ref=experiments'
(Invoke-RestMethod $api1) | Where-Object { $_.name -like '*.json' } | ForEach-Object {
    curl.exe -L $_.download_url -o (Join-Path 'legacy_models' $_.name)
}
$api2 = 'https://api.github.com/repos/atenaraeisi/GidNET-Qubit-Reuse-Algorithm/contents/ml_ridge_multistep25_v1?ref=experiments'
(Invoke-RestMethod $api2) | Where-Object { $_.name -like '*TRAIN_ONLY.json' } | ForEach-Object {
    curl.exe -L $_.download_url -o (Join-Path 'legacy_multistep' $_.name)
}

python scripts/audit_ridge_compatibility.py `
    --checkpoint-dir legacy_models `
    --multistep-checkpoint-dir legacy_multistep `
    --legacy-structural-csv legacy_data/exp4d_features_all.csv `
    --legacy-compiled-csv legacy_data/exp4c1_features.csv `
    --emit-reference-stats legacy_data/frozen_legacy_reference_stats.json `
    --out ridge_compatibility_report.json
```

از اجرای همین Audit انتظار داریم: ۳۰ JSON تاریخی صحیح، ۴ مدل جدید با schema صحیح، ۱۵ مدار/۱٬۲۶۷ Plan در دیتاست تاریخی، و اختلاف عددی قابل گزارش در نرمال‌سازی ۲۳ ویژگی. فایل `frozen_legacy_reference_stats.json` برای بازتولید تاریخی است، نه استفاده خودکار در آموزش مدل جدید.

**محدودیت:** هنوز parity بین مسیر کامپایل GidNET و `StaticPlanMaterializer` و داده‌های بنچمارک‌های CaQR/DQCC اجرا نشده. قبل از اعلام مدل نهایی، این آزمون‌ها الزامی‌اند.
