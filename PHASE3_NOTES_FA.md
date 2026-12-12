# Phase 3 — Search Engine (بدون Routing)

## وضعیت

هستهٔ Search قابل‌اجرا است و خروجی‌های آن **فقط Reuse Plan معتبر و امتیاز پیش‌بینی‌شده/Heuristic** است؛ هیچ ادعای کاهش فیزیکی SWAP یا Depth تا پیش از Routing وجود ندارد.

- `random_beam` / `adaptive_beam`: هر دو نیازمند **Predictor واقعی سازگار با تابع هدف** هستند؛ Random Beam گسترش لایه را تصادفی انجام می‌دهد ولی **انتخاب نهایی با همان Predictor** است. هر دو Original را به عنوان گزینهٔ No Repair نگه می‌دارند.
- `structural_beam`: کنترل بدون ML، امتیاز lexicographic بر اساس Quotient Interaction Graph، بدون Coupling Map. صرفاً Structural Proxy است، نه پیش‌بینی آموزش‌دیدهٔ SWAP یا Depth.
- `random_uniform`: کنترل بدون ML؛ گسترش Beam تصادفی و انتخاب نهایی تصادفی در میان Candidateهای دیده‌شده. امتیاز تصادفیِ آن **هیچ معنی فیزیکی ندارد**.

تمام Candidateهای امتیازدهی‌شده از `ValidityAwareEngine` مرحلهٔ دوم عبور می‌کنند: **ماتریس مجازبودن Edge + کنترل افزایشی Cycle + Full Independent Checker اجباری**. تنها دو Operator، `suffix_swap` و `chain_transfer` هستند. Search روی Plan اولیه با همان عرض باقی می‌ماند؛ مسیرهای چندمرحله‌ای اجازه دارند موقتاً امتیاز منفی داشته باشند.

## اجرا در PowerShell

در پوشهٔ اصلی پروژه و محیط Qiskit فعال:

```powershell
python -m pip install -e ".[test]"
python -m pytest -v
python examples/search_synthetic.py
python examples/search_qasm.py examples/sample_static.qasm examples/sample_plan.json --policy structural_beam --objective swap_count --budget 120 --out phase3_structural.json
python examples/search_qasm.py examples/sample_static.qasm examples/sample_plan.json --policy random_uniform --objective routed_depth --budget 120 --out phase3_random.json
```

در مثال سادهٔ `sample_static.qasm` تعامل ۲-کیوبیتی وجود ندارد، بنابراین **انتظار بهبود Structural Score نداریم**؛ برای تست مسیر QASM و Validity است.

## استفاده از API

```python
from qubit_reuse_repair import (ReusePlan, RepairConfig, SearchLimits,
                                SearchEngine, ValidityAwareEngine, StructuralScorer)
from qiskit import QuantumCircuit

circuit = QuantumCircuit.from_qasm_file('examples/sample_static.qasm')
plan = ReusePlan.from_json(open('examples/sample_plan.json').read())
config = RepairConfig(search_policy='structural_beam', model='none', objective='swap_count',
                      max_depth=5, budget=120, beam_width=5)
engine = ValidityAwareEngine.from_circuit(circuit)
scorer = StructuralScorer.from_circuit(circuit)
result = SearchEngine(engine, config, scorer, limits=SearchLimits()).run(plan)
print(result.selected.chains, result.to_dict())
```

## اتصال Ridge قدیمی

مسیر انتخابگر آموزش‌دیده آماده است، اما **هیچ مدلِ قابل‌اتکا برای CaQR/DQCC همراه بسته ارائه نمی‌شود**. کلاس `RidgeDeltaScorer` می‌تواند وزن‌های JSON قدیمی را بارگذاری کند، مشروط به این‌که `feature_provider` *دقیقاً ویژگی‌های از پیش نرمال‌شدهٔ مدار* را با تعریف ۲۵ ویژگی، به‌خصوص `logical_depth` و `norm_depth`، ارائه دهد. مدل قدیمی روی Delta ویژگی‌های نرمال‌شدهٔ هر مدار آموزش دیده است و سپس خودش Delta را با `feature_mean` و `feature_sd` موجود در JSON استاندارد می‌کند. برای مدار جدید نمی‌توان به جای آن، ویژگی خام یا نرمال‌سازی دلخواه داد.

```python
from qubit_reuse_repair import RidgeDeltaScorer, RepairConfig, SearchEngine

# feature_provider(plan) -> dict of the EXACT 25 legacy per-circuit normalized features;
# constructed only after the compatible feature/compilation adapter is available.
predictor = RidgeDeltaScorer.from_file(
    'path/to/exact_loco_swap_model.json',
    feature_provider,
    expected_objective='swap_count',
    heldout_circuit='sym9_146.qasm',
)
cfg = RepairConfig(search_policy='random_beam', model='ridge', objective='swap_count')
result = SearchEngine(engine, cfg, predictor).run(plan)
```

هیچ `feature_provider` ساختگی/Approximate به‌عنوان پیش‌فرض قرار نداده‌ایم؛ اگر Predictor لازم موجود نباشد `SearchEngine` **خطا می‌دهد**. مدل هدف SWAP برای Depth قابل استفاده نیست و برعکس. برای Generator جدید باید استخراج ویژگی و آموزش/Validation بدون Leakage انجام شود. نتایج تاریخی `adaptive_full` صرفاً راهنمای طراحی هستند و نتایج این پیاده‌سازی تازه محسوب نمی‌شوند.

## محدودیت‌های مهم و تصمیم‌ها

1. بودجه `budget=120` حداکثر **Candidate معتبر یکتای امتیازدهی‌شده** است؛ `raw_attempt_budget=2400` سقف تلاش‌های خام Mutation، و `max_attempts_per_operator=180` سقف پیمایش خام هر Operator در هر گسترش. تعداد Invalidها و Total Valid Checks در خروجی دیده می‌شود؛ بودجه‌های Search و Routing را با هم قاطی نکنید.
2. زیرمجموعهٔ اولیهٔ تلاش‌های خام از ترتیب قطعی Operator می‌آید و بعد از Full Validation تصادفی مرتب می‌شود. پس محدودسازی Raw به معنی **نمونه‌گیری یکنواخت از کل فضای همسایگی نیست**؛ این نکته برای مقایسهٔ مقاله باید ثبت شود.
3. سیاست `random_uniform` و `random_beam` با Seed یکسان، تا قبل از امتیازدهی از مراحل گسترش تصادفی هم‌ساختار استفاده می‌کنند؛ اما انتخاب نهایی متفاوت است.
4. `selected_score` در Ridge به معنای **Gain پیش‌بینی‌شدهٔ درصدی** در صورت سازگاری دقیق مدل/ویژگی است. در Structural Beam یک Tuple مقایسه‌ای و در Random Uniform یک اولویت تصادفی است؛ این‌ها به هیچ وجه مقادیر قابل قیاس یا Gain واقعی نیستند.
5. `objective` فقط `swap_count` یا `routed_depth` است. **بدون تابع ترکیبی و بدون قید افزایش معیار دیگر**. در کنترل‌های بدون ML، Objective فعلاً فقط برچسب آزمایش است چون یک Heuristic مشترک استفاده می‌شود؛ اتصال Predictor هدف‌ویژه را باید جداگانه Validate کرد.
6. `final_selection` در `RepairConfig` فعلاً فقط یک تنظیم قراردادی است؛ Final Guard و Routing **در Phase 3 اجرا نمی‌شوند**. در Phase بعد Adapter هر Generator، Dynamic Circuit Compiler، بررسی Semantic و Router اضافه می‌شود.
7. Checker فقط محدودهٔ مدارهای استاتیک با Gate، Barrier و Measurement انتهایی را پشتیبانی می‌کند. اعتبار semantic مدارهای Dynamic هنوز جداست.

## تبار کد

- `adaptive_repair_cached.py` برای منطق Search چندمرحله‌ای، انتخاب با Gain پیش‌بینی‌شده و نقش Random/Guided Beam.
- `reuse_audit_fixed/pilot_code/structural_beam_equal_budget_v1.py` برای Structural Proxy و Negative Controls.
- `reuse_audit_fixed/pilot_code/{reuse_validity.py,plan_space.py,validity_aware_neighbors.py}` برای فیلتر کردن تغییرات، Full Checker، Compatibility Matrix و Cycle Check.

تمام آن‌ها از شاخهٔ `experiments` مخزن قدیمی در تاریخ توسعهٔ این بسته بررسی شده‌اند. این نسخه **بازپیاده‌سازی ماژولار** است، نه ادعای بازتولید بایت‌به‌بایت انتخاب‌های ۱۷۹ Plan قدیمی؛ انتخاب‌های همسایه، نحوهٔ تخصیص Budget و Normalization ممکن است متفاوت باشد. نتایج جدید باید مجدداً اندازه‌گیری شوند.
