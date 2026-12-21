# Topic research backlog (T01–T20)

> وضعیت: هیچ موضوعی هنوز validate_note را کامل پاس نکرده است. برای هر موضوع حداقل ۸ کوئری/۸ منبع (core) یا ۵/۵ (peripheral) + Round C خصمانه لازم است. websearch در این محیط 403 بود؛ جلسه بعد باید با ابزار جستجو/مرورگر تکمیل شود.

| # | Topic | Tier | First questions to answer | Verified leads (این جلسه) |
|---|-------|------|---------------------------|---------------------------|
| T01 | Market coverage & data availability | core | کدام بازار داده قانونی/ارزان/پایدار دارد؟ TSETMC/کدال/طلا/تتر از داخل و خارج؟ | pytse-client [S14]، EDGAR [S13]، COT [S16]، FRED [S17] |
| T02 | Market & price data infra | core | DuckDB/Parquet vs TSDB؟ point-in-time و داده خام immutable؟ | طراحی اولیه در architecture |
| T03 | Alternative, on-chain & macro | core | کدام datasets ارزش افزوده بعد از هزینه دارند؟ هزینه/ToS؟ | FRED [S17]، COT [S16]؛ on-chain و Trends تأییدنشده |
| T04 | Technical analysis engine | core | کتابخانه درست/فعال؟ شواهد academic TA؟ signal schema قابل تست؟ | — |
| T05 | Fundamental analysis engine | core | EDGAR/XBRL و کدال؛ دقت استخراج LLM؛ DCF/multiples؛ تورم ایران | EDGAR API [S13] |
| T06 | Quant/ML forecasting & regime | core | baselineها؛ regime detection؛ GARCH/HAR؛ TFT/PatchTST/foundation models؛ GNN/causal | — |
| T07 | Validation/backtest/anti-overfit | core | موتور بک‌تست؛ مدل‌سازی صف/حدنوسان؛ CPCV/DSR/PBO؛ immutable log | Nautilus [S3]، vectorbt [S4]، backtrader [S5]، Freqtrade [S6] |
| T08 | News & social sentiment | core | دسترسی/ToS پلتفرم‌ها؛ NLP فارسی/چندزبانه؛ bot detection؛ narrative | ParsBERT [S15] |
| T09 | Analyst claim extraction & scoring | core | schema ادعا؛ دقت LLM؛ Brier/calibration/Elo؛ alpha vs beta؛ anti-gaming | — |
| T10 | Feedback & learning system | core | پروفایل تحلیلگر/ایجنت؛ bandit routing؛ post-mortem؛ drift؛ اخلاق | — |
| T11 | Agentic architecture | core | توپولوژی؛ فریمورک؛ memory؛ guardrails؛ observability؛ LLM contamination | LangGraph [S11]، CrewAI [S12] |
| T12 | Bot builder & execution | core | DSL/spec؛ sandbox؛ اتصال صرافی/کارگزاری؛ kill-switch؛ متن‌به‌ربات | Nautilus [S3]، Freqtrade [S6] |
| T13 | Risk & portfolio management | core | sizing؛ VaR/CVaR؛ stress تست؛ Black-Litterman/HRP؛ ریسک ایران | — |
| T14 | Options, derivatives & binary | core | volatility surface؛ Greeks؛ GEX؛ آپشن تهران؛ سیاست باینری | — |
| T15 | Iran-market specifics | core | صف/حدنوسان؛ داده داخل/خارج؛ حباب سکه؛ تحریم/میزبانی؛ SEO | pytse-client [S14]، ParsBERT [S15] |
| T16 | Platform engineering & topology | core | monolith vs microservice؛ صف/زمان‌بندی؛ GPU/LLM؛ hosting هیبرید؛ هزینه | OpenAI [S1][S2] |
| T17 | Legal, compliance & ethics | core | تعریف مشاوره سرمایه‌گذاری؛ ToS scraping؛ GDPR؛ مجوز ایران؛ باینری | — (فقط پرچم) |
| T18 | Competitive & open-source landscape | peripheral | رقبا/اوپن‌سورس؛ white space؛ چه چیزی را adopt کنیم؟ | OpenBB [S18]، Qlib [S7]، FinRL/FinGPT/FinRobot [S8][S9][S10] |
| T19 | Product/UX & explainability | peripheral | داشبورد RTL/جلالی؛ signal card؛ alert ترکیبی؛ ژورنال؛ جلوگیری از overtrading | — |
| T20 | Evaluation, KPIs & cost model | peripheral | KPI سیگنال/تحلیلگر/ایجنت؛ SLO داده؛ unit economics؛ shadow mode | قیمت API [S2] |
