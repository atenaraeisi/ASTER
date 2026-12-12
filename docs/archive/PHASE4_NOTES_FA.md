# Phase 4 — Common Feature Pipeline and Explicit Plan Adapters

## وضعیت واقعی

**انجام شده:** استخراج ۲۵ ویژگی ساختاری مستقل از GidNET/CaQR/DQCC از روی مدار اصلی و Reuse Plan؛ نرمال‌سازی ثابت per-circuit؛ Bridge مخصوص ورودی ۲۵ستونی Ridge تاریخی؛ ورودی Explicit Chains برای سه Generator، با Remapping صریح شناسه‌ها؛ اسکریپت تطبیق ۲۵ ویژگی ساختاری با کد مرجع `exp4d_features.py`.

**انجام نشده:** خواندن خودکار خروجی native CaQR و DQCC بدون دانستن schema آن‌ها؛ تولید مدار دینامیکی (Plan Materializer) مستقل از Generator؛ تولید `logical_depth` و `norm_depth` بدون کامپایل؛ آموزش مدل جدید Ridge روی CaQR/DQCC؛ Routing و Final Guard؛ اعتبارسنجی semantic equivalence.

**بسیار مهم:** در کد تاریخی ۲۵ ورودی Ridge برابر است با ۲۳ ویژگی از `exp4d_features.plan_features` + `logical_depth` + `norm_depth`. دو مورد پایانی باید با مسیر **همان کامپایل/نرمال‌سازی** محاسبه شوند، نه با depth مدار منطقی اولیه یا تابع تقریبی. فایل‌های historical `ridge_nb_loco_v1` روی ۱۵ مدار قدیمی train شده‌اند و **مدل معتبر برای CaQR/DQCC محسوب نمی‌شوند**.

## نصب و تست در Windows PowerShell

```powershell
# بعد از Extract روی همان پوشهٔ پروژه، در محیط (caqr-qiskit045-env)
python -m pip install -e ".[test]"
python -m pytest -v
python examples/inspect_features_qasm.py examples/sample_static.qasm examples/sample_plan.json --out phase4_features.json
python examples/inspect_features_qasm.py examples/feature_parity_static.qasm examples/feature_parity_plan.json --out phase4_feature_demo.json
```

برای مثال دوم، `feature_parity_plan.json` یک Plan واحد معتبر است؛ فایل `feature_parity_plans.json` مجموعه‌ای از چند Plan برای تست Parity است.

برای تطبیق واقعی با نسخه تاریخی از `exp4d_features.py` روی Qiskit خودت:

```powershell
# ابتدا فایل exp4d_features.py از شاخهٔ experiments مخزن قبلی را کنار پروژه ذخیره کن:
python scripts/verify_legacy_features.py `
  --qasm examples/feature_parity_static.qasm `
  --plans examples/feature_parity_plans.json `
  --legacy-features-py "C:\\path\\to\\GidNET-Qubit-Reuse-Algorithm\\exp4d_features.py" `
  --tol 1e-9
```

این اسکریپت ابتدا Checker را اجرا می‌کند، بعد ۲۵ ویژگی ساختاری فعلی را با نام‌های موجود در مرجع، با tolerance داده‌شده مقایسه می‌کند. این آزمایش فقط Feature Parity را بررسی می‌کند و هنوز `logical_depth`, `norm_depth` را بازتولید نمی‌کند.

## API استخراج Feature و اتصال Ridge

```python
from qubit_reuse_repair import (
    ReusePlan, StructuralFeatureExtractor, LegacyFeatureBridge,
    RidgeDeltaScorer, RepairConfig, SearchEngine, ValidityAwareEngine,
)

extractor = StructuralFeatureExtractor(original_qiskit_circuit)

# باید با compiler واقعی ساخته شود، روی original و همه candidateها دقیقاً یکسان:
def compile_depths(plan: ReusePlan) -> tuple[float, float]:
    dynamic_circuit = actual_compiler.materialize(original_qiskit_circuit, plan)
    normalized_circuit = actual_compiler.normalize_for_routing(dynamic_circuit)
    return dynamic_circuit.depth(), normalized_circuit.depth()

# freeze -> مجموعه صریحِ بدون label، پیش از اجرای Search؛ برای بازتولید تاریخی
# باید دقیقاً pool مورد استفاده آن آزمایش قدیمی را استفاده کرد.
reference_plans = [...]  # از پیش تعریف‌شده/قفل‌شده
provider = LegacyFeatureBridge(extractor, compile_depths, reference_plans)

scorer = RidgeDeltaScorer.from_file(
    'EXACT_model_checkpoint.json', provider,
    expected_objective='swap_count', heldout_circuit='EXACT_heldout_circuit.qasm'
)
validator = ValidityAwareEngine.from_circuit(original_qiskit_circuit)
config = RepairConfig(objective='swap_count', search_policy='random_beam',model='ridge')
result = SearchEngine(validator, config, scorer).run(initial_plan)
```

این قطعه **الگوی اتصال** است؛ کد `actual_compiler` نمونه و placeholder است و در بسته پیاده نشده. برای CaQR/DQCC مدل جدید را فقط پس از جمع‌آوری دادهٔ مستقل و آزمایش Cross-Validation train می‌کنیم. هر `RidgeDeltaScorer` مخصوص یکی از دو Objective است؛ برای Depth مدل جداگانه لازم است.

### Plan Adapter

```python
from qubit_reuse_repair import CaQRChainsAdapter
adapter = CaQRChainsAdapter(native_to_logical={0:3,1:0,2:1,3:2})
common_plan = adapter.to_common(original_circuit, native_ordered_chains)
```

`native_ordered_chains` باید **از قبل** به صورت لیست Chainهای مرتب صادر شده باشد. این کلاس، parser خودکار فایل خروجی Native CaQR/DQCC نیست؛ بدون schema واقعی آن Generator نمی‌توان چنین ادعایی کرد. برای `materialize` باید callback یکسان برای Original/Repaired عرضه شود، و تا آن زمان خطای روشن می‌دهد.

## Methodology و محدودیت‌ها

- `StructuralFeatureExtractor` فقط از logical circuit و Reuse Plan استفاده می‌کند؛ به Routing Seed یا SWAP/Depth فیزیکی دسترسی ندارد.
- `FrozenFeatureNormalizer` به‌صورت صریح روی یک pool بدون Label فیت و قبل از Search قفل می‌شود. Freeze بودن مهم است: افزودن Candidate جدید نباید نرمال‌سازی قبلی را جابه‌جا کند. مقادیر NaN و ستون‌های ثابت مثل کد تاریخی به مقدار z=0 تبدیل می‌شوند.
- در آزمایش قدیمی، per-circuit normalization از کل `catalog` استفاده می‌کرد. بازتولید دقیق عملکرد قبلی مستلزم همان Catalog، همان Compiler و همان مدل برای LOCO است. ساختن یک Reference Pool جدید و استفاده از همان وزن‌ها **بازتولید آزمایش قدیمی نیست**.
- `legacy_features.py` از خود مخزن پژوهشی user جدا شده و فقط در ابزار **verification** با مسیر فایل صریح خوانده می‌شود؛ هیچ Generator package در Production core import نشده است.
- `inspect_features_qasm.py` مقادیر NaN را به `null` در JSON تبدیل می‌کند؛ `null` به معنی نبود تعریف معنادار یک ویژگی در آن مدار است، نه Gain صفر.
- خروجی این مرحله فقط feature + adapter contract است؛ `physical_gain_measured` همچنان false می‌ماند.

## مرحله بعد

Phase 5: اضافه کردن Materializer مشترک/سازگار (با کنترل Reset/Measurement و Semantic Tests) برای هر Generator و سپس Routing backend + دو حالت `predict_only` و `route_guarded`. آموزش/اعتبارسنجی روی CaQR/DQCC باید مستقل و قابل بازتولید طراحی شود.
