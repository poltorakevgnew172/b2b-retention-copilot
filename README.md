# ?? B2B Customer Retention & Churn Prevention Copilot

»нтеллектуальный B2B-дашборд дл€ превентивного удержани€ корпоративных клиентов и защиты регул€рной выручки (MRR). —истема подключаетс€ к облачной базе **PostgreSQL (Neon)**, вы€вл€ет компании с критическим падением продуктовой активности и использует **GigaChat API** дл€ генерации персональных стратегий возврата и писем Ћѕ–.

## ?? јрхитектура проекта
- `database.py` Ч слой работы с облачным PostgreSQL (`psycopg2`), инициализаци€ схемы и транзакционное обновление статусов (`Human-in-the-Loop`).
- `ai_strategist.py` Ч интеграци€ с **GigaChat API**, структурированный вывод (JSON) с диагностикой причин оттока и генерацией коммерческих офферов.
- `dashboard.py` Ч интерактивный веб-интерфейс на **Streamlit** с расчетом KPI-метрик (`Total MRR`, `MRR at Risk`) и управлением воронкой удержани€.

## ?? Ѕыстрый старт

1.  лонируйте репозиторий и установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```
2. —оздайте файл `.env` на основе `.env.example` и укажите ключи:
   ```env
   GIGACHAT_CREDENTIALS=ваш_ключ_сбер_студии
   POSTGRES_DSN=postgresql://user:pass@host/dbname?sslmode=require
   ```
3. «апустите веб-приложение:
   ```bash
   streamlit run dashboard.py
   ```