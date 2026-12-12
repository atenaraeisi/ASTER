# Phase 6 — Routing و Final Guard

## خلاصه وضعیت

این مرحله دو بخش را تکمیل می‌کند:

1. **Routing Backend مستقل از Generator**: `QiskitSabreRouter` برای یک مدار کامپایل‌شده و `CouplingMap` مشخص با `transpile` از SABRE layout، SABRE routing و `optimization_level=1` استفاده می‌کند. `swap_count` از `routed.count_ops().get('swap', 0)` و `routed_depth` از `routed.depth()` گرفته می‌شود. مقدارهای دیگر از جمله تعداد Gateها و زمان Routing هم ثبت می‌شوند.
2. **Final Selection**: `select_routed_plan` دو مدار ساخته‌شده با `StaticPlanMaterializer` را دریافت می‌کند. در `route_guarded`، Original و Repaired با **یک seed یکسان** Route می‌شوند و فقط بر اساس هدف انتخابی (SWAP **یا** Depth) نسخهٔ بهتر را برمی‌گرداند. در Tie، Original را نگه می‌دارد. اگر دو Plan یکی باشند فقط یک Routing انجام می‌دهد. خروجی، خود مدار **رِوت‌شده** برنده است.

همچنین `Original Best-of-2` اختیاری برای کنترل منصفانهٔ بودجه پیاده شده: یک Routing اضافه از Original با seed دوم اجرا می‌شود؛ دو Route از Original با دو Route Original+Repaired مقایسه می‌شوند. **این Routing سوم هزینهٔ اجرای روش اصلی نیست و نباید در شمارش آن پنهان شود.**

- حالت `predict_only`: فقط Plan منتخب Search یک بار Route می‌شود؛ هیچ درصد Gain فیزیکی نسبت به Original گزارش نمی‌شود، چون Original Route نشده است.
- حالت `route_guarded`: Original و Candidate هر دو Route می‌شوند؛ در همان نتایج اندازه‌گیری‌شده بهبود منفی نسبت به Original ممکن نیست، اما این **تضمین عملکرد مورد انتظار در Seed دیگر یا دستگاه واقعی نیست**.
- اگر مقدار اولیهٔ هدف صفر باشد، `actual_gain_pct` برابر `null` خواهد بود (تقسیم بر صفر نمی‌کنیم).
- هر دو متریک همیشه گزارش می‌شوند، ولی فقط یکی معیار انتخاب است. تابع هدف ترکیبی و محدودیت روی متریک دیگر نداریم.
- اگر Router خطا بدهد یا خروجی نامعتبر باشد، کد خطا می‌دهد؛ Gain صفر ساختگی گزارش نمی‌کند.

## نکتهٔ روش‌شناختی مهم

تعریف **متریک** و تنظیمات Router با `router_template.py` تاریخی همسوست: `SABRE/SABRE/optimization_level=1` و `count_ops['swap']`، `depth()`. اما **کامپایلر جدید `StaticPlanMaterializer` با مسیر `GidNET.compile_to_dynamic_circuit` و `normalize_active_reset` تاریخی یکسان نیست**؛ بنابراین مقادیر عددی قبلی را بدون اجرای Parity مستقل با خروجی جدید یکی ندانید. `depth()` عمق گیت‌های خروجی Transpiler است، نه مدل زمان‌بندی کالیبرهٔ سخت‌افزار.

منطقه پشتیبانی‌شده مثل قبل: مدار منبع استاتیک با Gateهای پشتیبانی‌شده و Measurement نهایی. Native Parserهای CaQR و DQCC و اثبات Semantic Equivalence عمومی هنوز موجود نیستند. مدل Ridge برای تعمیم به خروجی Generatorهای جدید نیاز به Pipeline کامپایل/ویژگی کاملاً سازگار و Validation مستقل دارد.

## نصب و تست — Windows PowerShell

در ریشهٔ Extractشدهٔ `qubit-reuse-repair`، با محیط `caqr-qiskit045-env` فعال:

```powershell
python -m pytest -v
python -m pytest tests/test_routing_selection.py -v
python -m pytest tests/test_routing_qiskit_optional.py -v
```

اگر نصب `python -m pip install -e ".[test]"` به علت عدم دسترسی به `setuptools>=68` شکست خورد، **خطای نصب را با خطای تست اشتباه نگیرید**. اگر `pytest` و import پروژه مانند مراحل قبل کار می‌کنند، نیازی به نصب دوباره نیست. در غیر این صورت ابتدا این دستور را امتحان کنید (به شرط نصب setuptools در محیط فعلی):

```powershell
python -m pip install -e . --no-build-isolation --no-deps
```

اگر Qiskit در محیط کاربر نصب شده باشد، انتظار داریم تست‌های Routing Qiskit هم به‌جای Skip اجرا شوند. در محیط تولید این بسته Qiskit موجود نبود؛ تست Qiskit-end-to-end هنوز باید روی سیستم کاربر تأیید شود.

## مثال ۱: Routing دو Plan آماده از Phase 5

```powershell
python examples/route_qasm_pair.py `
    examples/feature_parity_static.qasm `
    examples/feature_parity_plan.json `
    examples/phase5_alternative_plan.json `
    --objective swap_count `
    --mode route_guarded `
    --topology line --physical-qubits 3 `
    --seed 200 --control-second-seed 201 `
    --out-dir phase6_pair_swap
```

خروجی: `routing_report.json` و فایل‌های `original_routed.qasm`, `candidate_routed.qasm`, `selected_routed.qasm`, `control_original_second_routed.qasm`. هیچ Seed یا Planی بعد از دیدن نتایج تغییر نمی‌کند؛ نام پوشهٔ خروجی را برای اجرای تازه عوض کنید یا با آگاهی از بازنویسی `--overwrite` بدهید.

برای Depth:

```powershell
python examples/route_qasm_pair.py `
    examples/feature_parity_static.qasm `
    examples/feature_parity_plan.json `
    examples/phase5_alternative_plan.json `
    --objective routed_depth --mode route_guarded `
    --topology line --physical-qubits 3 `
    --seed 202 --out-dir phase6_pair_depth
```

## مثال ۲: اجرای یکپارچهٔ Repair + Routing

روش ML هنوز نیاز به مدل و ویژگی سازگار دارد. این CLI عمداً دو Policy بدون مدل را ارائه می‌دهد:

```powershell
python examples/repair_and_route_qasm.py `
    examples/sample_static.qasm examples/sample_plan.json `
    --policy structural_beam --objective swap_count `
    --budget 120 --max-depth 5 --beam-width 5 `
    --topology line --physical-qubits 3 `
    --seed 200 --out-dir phase6_search_route
```

یا:

```powershell
python examples/repair_and_route_qasm.py `
    examples/sample_static.qasm examples/sample_plan.json `
    --policy random_uniform --objective routed_depth `
    --budget 60 --max-depth 3 `
    --topology line --physical-qubits 3 `
    --seed 203 --control-second-seed 204 `
    --out-dir phase6_random_depth
```

`phase6_search_route/routing_report.json` شامل نتیجهٔ Search و انتخاب فیزیکی خواهد بود. در مثال کوچک ممکن است Original برنده شود یا Gain صفر باشد و این خطا نیست.

### حالت یک Routing

```powershell
python examples/repair_and_route_qasm.py `
    examples/sample_static.qasm examples/sample_plan.json `
    --policy structural_beam --objective swap_count `
    --mode predict_only --topology line --physical-qubits 3 `
    --out-dir phase6_predict_only
```

در این حالت `actual_gain_abs` و `actual_gain_pct` مقدار `null` دارند، چون Original اندازه‌گیری نشده است.

### Heavy-Hex تاریخی

برای تنظیمات مشابه توپولوژی آزمایش قبلی می‌توان `--topology heavy_hex7` گذاشت و `--physical-qubits` را حذف کرد. اجرای آن از مثال Line کندتر است. باز هم نتایج مستقیم با اعداد تاریخی قابل مقایسه نیستند مگر کل مسیر Reset و Materialization یکسان شود.

## API پژوهشی

```python
from qubit_reuse_repair import (
    ReusePlan, RepairConfig, SearchLimits, QiskitSabreRouter,
    make_coupling_map, repair_and_route
)

router = QiskitSabreRouter(make_coupling_map('line', physical_qubits=5))
config = RepairConfig(
    objective='swap_count', search_policy='structural_beam', model='none',
    max_depth=5, budget=120, final_selection='route_guarded')
result = repair_and_route(
    source_qc, ReusePlan.from_chains(ordered_chains),
    config=config, backend=router,
    limits=SearchLimits(), evaluation_seed=200,
    control_second_seed=201,
)
final_plan = result.final_plan
final_routed_circuit = result.final_routed_circuit
report = result.to_dict()
```

برای Ridge، در API باید `scorer` واقعیِ سازگار با Feature Pipeline قبلی، Objective و داده‌های Training ارائه شود؛ **هیچ وزن ساختگی یا مدل آموزش‌ندیده‌ای جایگزین نمی‌شود**. این مرحله انتخاب بهترین روش Search را ادعا نمی‌کند.

## مرحلهٔ بعدی پیشنهادی

- اتصال واقعی Feature Bridge به دو ویژگی کامپایل‌شده، مدل Ridge آموزش‌دیده و سیاست‌های `random_beam`/`adaptive_beam`؛ سپس اعتبارسنجی مجزا روی CaQR و DQCC.
- توسعهٔ Parserها برای Native Output Generatorها.
- ارزیابی روی تعداد زیاد مدار، با گزارش همهٔ موارد و Macro Average در سطح مدار و نسخه/Seedهای قفل‌شده.
