# Phase 5 — Static Plan Materializer (Generator-Neutral)

## وضعیت دقیق

**پیاده‌سازی شده:** `StaticPlanMaterializer` یک `QuantumCircuit` استاتیک و یک `ReusePlan` معتبر با شناسه‌های logical را می‌گیرد و یک `QuantumCircuit` دینامیک با عرض برابر با تعداد chainهای فعال + کیوبیت‌های غیرفعال می‌سازد. `reset` پیش از نخستین عملیات هر logical qubit جانشین قرار می‌گیرد. وابستگی عملیات روی هر logical qubit و clbit، ترتیب gateها، مقصد Measurement، global_phase و تعداد clbitها حفظ می‌شود. بررسی گراف ایستا توسط `ReuseValidityChecker` **قبل از** کامپایل انجام می‌شود. `materialize_pair` برای Original و Repaired از یک Checker و Compiler استفاده می‌کند، شرط حفظ عرض را تحمیل می‌کند و دو مدار جدا برمی‌گرداند.

**پیاده‌سازی نشده:** Native parser برای خروجی داخلی CaQR/DQCC/GidNET، پشتیبانی عمومی از mid-circuit measurement/conditional/reset در ورودی، equivalence عمومی Quantum Output State، اتصال واقعی Router، SWAP/Routed Depth، Final Guard، آموزش Ridge سازگار با CaQR/DQCC. توزیع خروجی کلاسیک روی مدارهای کوچک دارای Measurement با تست Statevector branching مقایسه می‌شود؛ این تست، اثبات عام semantic equivalence نیست.

**پیوند به Adapterها:** `ExplicitChainsAdapter` هر سه نام Generator را پشتیبانی می‌کند، اما `native_plan` باید قبلاً به ordered chains تبدیل شده باشد. با `compile_plan=StaticPlanMaterializer(source_qc)` یک Materializer یکسان برای خروجی هر سه Generator قابل استفاده است. از این مرحله به بعد Renderer یا Mapper خود Generator لازم نیست، ولی Parity عددی با کامپایلرهای بومی آن‌ها هنوز اندازه‌گیری نشده است.

## اجرای تست در Windows PowerShell

بعد از Extract نسخه جدید و با فعال بودن محیط `caqr-qiskit045-env`، از ریشه پروژه:

```powershell
python -m pip install -e ".[test]"
python -m pytest -v
python -m pytest tests/test_materializer_qiskit_optional.py -v
```

### مثال قابل‌اجرا روی مدار چهارکیوبیتی واقعی

```powershell
python examples/materialize_qasm.py `
    examples/feature_parity_static.qasm `
    examples/feature_parity_plan.json `
    --candidate-plan examples/phase5_alternative_plan.json `
    --out-dir phase5_compiled
```

انتظار: دو فایل `phase5_compiled/original.qasm` و `phase5_compiled/repaired.qasm`، و گزارش `materialization_report.json`. هر دو **۲ کیوبیت فیزیکی**، **۲ Reset** و **۴ Measurement** خواهند داشت. این‌ها شمارش ساختار مدارند، نه نتیجه Routing.

### نمایش API

```python
from qubit_reuse_repair import ReusePlan, StaticPlanMaterializer, DQCCChainsAdapter

materializer = StaticPlanMaterializer(source_circuit)
adapter = DQCCChainsAdapter(compile_plan=materializer)
original = adapter.to_common(source_circuit, native_ordered_chains)
# بعد از Search، یک candidateِ معتبر و هم‌عرض داریم:
repaired = ReusePlan.from_chains(repaired_ordered_chains)
pair = materializer.materialize_pair(original, repaired)

# برای Phase 6: هر دو مدار pair.original.circuit و pair.repaired.circuit
# باید با Router و Coupling Map یکسان و با Seedهای مشخص ارزیابی شوند.
```

عبارت `native_ordered_chains` **placeholder** است؛ parser خروجی native به‌صورت خودکار پیاده نشده است.

## Methodology و تست‌ها

- دادهٔ Qiskit به مدار با اندازه ثابت کامپایل می‌شود؛ نحوهٔ تنظیم Chainها مستقل از Generator است.
- پیش از اضافه شدن Reset، ترتیب توپولوژیک عملیات با لحاظ dependencies کیوبیت/کلاسیک و reuse boundary ساخته می‌شود. از `lexicographical_topological_sort` برای ترتیب قطعی استفاده می‌شود.
- برای هر Reuse Boundary دقیقاً یک Reset داریم؛ Measurementهای منبع به همان classical bit index نگاشته می‌شوند.
- اگر Plan نامعتبر، Width نابرابر یا Source Circuit خارج از دامنه باشد، Fail Closed می‌کند.
- در `test_materializer_qiskit_optional.py` برای مثال Bell pairهای مستقل، توزیع احتمال تمام Classical Outputها با شبیه‌سازی شاخه‌ای Statevector محاسبه و مقایسه می‌شود. همچنین موارد inactive qubit، نبود cbit، reject Plan نامعتبر و یکسان بودن مسیر برای هر سه Adapter تست می‌شوند.
- برابری Gate Schedule با `compile_to_dynamic_circuit` تاریخی GidNET **ادعا نمی‌شود**. برای مقاله باید مقایسه‌های فیزیکی با مسیر کامپایل مشترک و تنظیمات Router ثابت گزارش شوند؛ همچنین بررسی‌های Semantic روی بنچمارک‌های بیشتری لازم است.

## وضعیت تست در محیط سازنده

در محیط ساخت این نسخه Qiskit موجود نبود؛ اجرای `PYTHONPATH=src python -m pytest -q` خروجی **49 passed, 5 skipped** داد. تست‌های مخصوص Materializer باید در محیط Qiskit 0.45.3 شما اجرا شوند. مرحلهٔ بعد به نتیجهٔ آن‌ها وابسته است.

## مرحله بعد

Phase 6: Routing backend قابل تزریق، استفاده از `MaterializationPair`، سنجش جداگانهٔ SWAP و Routed Depth، و مقایسهٔ منصفانه `predict_only` / `route_guarded` / `Original best-of-2`. جداسازی seedهای انتخاب و ارزیابی، زمان کامپایل/Route و نتایج هر دو معیار باید از ابتدا در پروتکل ثبت شوند.
