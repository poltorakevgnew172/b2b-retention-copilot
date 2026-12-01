import os
import json
import sqlite3
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

load_dotenv()

GIGACHAT_CREDENTIALS = os.getenv("GIGACHAT_CREDENTIALS", "").strip()
DB_PATH = "b2b_clients.db"

st.set_page_config(page_title="B2B Retention Copilot", page_icon="💼", layout="wide")


def get_db_connection():
    return sqlite3.connect(DB_PATH)


def init_b2b_database():
    """Создает локальную SQLite базу и наполняет её демо-данными при первом запуске."""
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS b2b_clients (
                client_id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT,
                contact_person TEXT,
                contact_email TEXT,
                plan_name TEXT,
                mrr_rub REAL,
                prev_month_actions INTEGER,
                curr_month_actions INTEGER,
                last_ticket_summary TEXT,
                retention_status TEXT DEFAULT 'active'
            );
        """)
        cur.execute("SELECT COUNT(*) FROM b2b_clients;")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                """INSERT INTO b2b_clients 
                   (company_name, contact_person, contact_email, plan_name, mrr_rub, prev_month_actions, curr_month_actions, last_ticket_summary) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    ('ООО «Вектор Логистик»', 'Игорь Соколов (CTO)', 'sokolov@vector-log.ru', 'Enterprise', 240000.00, 1450, 310, 'Жалоба: API выгрузки отчетов тормозит в часы пик, команда думает о переходе к конкуренту.'),
                    ('АО «СмартРитейл»', 'Елена Морозова (Head of Ops)', 'e.morozova@smartretail.ru', 'Business', 95000.00, 620, 140, 'Не смогли настроить интеграцию с 1С после обновления, менеджер не ответил за 2 дня.'),
                    ('ПАО «ТехноПром»', 'Дмитрий Волков', 'volkov@tekhnoprom.ru', 'Enterprise', 310000.00, 2100, 2250, 'Всё работает стабильно, запросили счет на продление на год.'),
                    ('ООО «ФинКорп»', 'Анна Белова (CFO)', 'belova@fincorp.ru', 'Business', 110000.00, 480, 95, 'Сотрудники перестали заходить в систему после смены руководителя отдела.'),
                    ('ООО «МедСервис Плюс»', 'Сергей Орлов', 'orlov@medplus.ru', 'Pro', 45000.00, 300, 290, 'Вопрос по добавлению 3 новых пользователей.'),
                ],
            )
        conn.commit()


def load_clients_df() -> pd.DataFrame:
    with get_db_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM b2b_clients ORDER BY mrr_rub DESC;")
        rows = cur.fetchall()
        columns = [desc[0] for desc in cur.description]
        return pd.DataFrame(rows, columns=columns)


def update_client_status(client_id: int, new_status: str):
    with get_db_connection() as conn:
        conn.execute(
            "UPDATE b2b_clients SET retention_status = ? WHERE client_id = ?;",
            (new_status, client_id),
        )
        conn.commit()


def safe_parse_json(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").removeprefix("json").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned, strict=False)


def generate_rescue_plan(client_row: dict) -> dict:
    with GigaChat(
        credentials=GIGACHAT_CREDENTIALS,
        scope="GIGACHAT_API_PERS",
        model="GigaChat-2",
        verify_ssl_certs=False,
    ) as giga:
        sys_prompt = (
            "Ты — директор по работе с корпоративными клиентами (VP of Customer Success) в B2B SaaS-компании.\n"
            "Проанализируй падение активности клиента и его последний тикет в поддержку.\n"
            "1. Сформулируй точную причину риска оттока.\n"
            "2. Предложи конкретный шаг для аккаунт-менеджера (аудит, скидка, выделенный инженер).\n"
            "3. Напиши короткое, убедительное письмо ЛПР на русском языке без канцелярита.\n"
            'Верни СТРОГО валидный JSON без пояснений вне фигурных скобок: '
            '{"risk_reason": "причина", "action_plan": "план действий", "email_draft": "текст письма"}'
        )
        user_data = (
            f"Компания: {client_row['company_name']} (Тариф: {client_row['plan_name']}, чек: {client_row['mrr_rub']} руб/мес)\n"
            f"Контакт: {client_row['contact_person']} ({client_row['contact_email']})\n"
            f"Активность в прошлом месяце: {client_row['prev_month_actions']} действий -> В этом месяце: {client_row['curr_month_actions']} действий.\n"
            f"Последний тикет в поддержку: {client_row['last_ticket_summary']}"
        )

        payload = Chat(
            model="GigaChat-2",
            messages=[
                Messages(role=MessagesRole.SYSTEM, content=sys_prompt),
                Messages(role=MessagesRole.USER, content=user_data),
            ],
            temperature=0.2,
        )
        response = giga.chat(payload)
        return safe_parse_json(response.choices[0].message.content)

# ==========================================
# ВЕБ-ИНТЕРФЕЙС (STREAMLIT)
# ==========================================

if not GIGACHAT_CREDENTIALS:
    st.error("❌ Заполни `GIGACHAT_CREDENTIALS` в файле `.env`!")
    st.stop()

init_b2b_database()
df = load_clients_df()

df["mrr_rub"] = df["mrr_rub"].astype(float)
df["activity_change_pct"] = (
    (df["curr_month_actions"] - df["prev_month_actions"]) / df["prev_month_actions"] * 100
).round(1)
risky_df = df[df["activity_change_pct"] < -40.0]

total_mrr = float(df["mrr_rub"].sum())
risk_mrr = float(risky_df["mrr_rub"].sum())

st.title("💼 B2B Customer Retention & Churn Copilot")
st.caption("Система превентивного удержания корпоративных клиентов (SQLite + GigaChat AI)")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Всего B2B клиентов", f"{len(df)}")
col2.metric("Общий MRR портфеля", f"{total_mrr:,.0f} ₽")
col3.metric("Клиентов в зоне риска", f"{len(risky_df)}", delta=f"-{len(risky_df)} опасных", delta_color="inverse")
col4.metric(
    "Выручка под угрозой (MRR at Risk)",
    f"{risk_mrr:,.0f} ₽",
    delta=f"-{round(risk_mrr / total_mrr * 100, 1)}%" if total_mrr else "0%",
    delta_color="inverse",
)

st.divider()

st.subheader("📊 Состояние клиентской базы")
display_df = df[
    ["company_name", "plan_name", "mrr_rub", "prev_month_actions", "curr_month_actions", "activity_change_pct", "retention_status"]
].copy()
display_df.columns = [
    "Компания",
    "Тариф",
    "MRR (₽/мес)",
    "Активность (прошл. мес)",
    "Активность (тек. мес)",
    "Динамика (%)",
    "Статус удержания",
]
st.dataframe(display_df, use_container_width=True, hide_index=True)

st.divider()

st.subheader("🚨 Churn Radar: AI-стратегии удержания (GigaChat)")

if risky_df.empty:
    st.success("Все клиенты показывают стабильную активность!")
else:
    for _, row in risky_df.iterrows():
        c_id = int(row["client_id"])
        with st.container(border=True):
            header_col, btn_col = st.columns([3, 1])
            with header_col:
                st.markdown(
                    f"### 🏢 {row['company_name']} — `{row['plan_name']}` | "
                    f"💸 **{float(row['mrr_rub']):,.0f} ₽/мес** (Активность: **{row['activity_change_pct']}%**)"
                )
                st.write(
                    f"**Контакт:** {row['contact_person']} (`{row['contact_email']}`) | "
                    f"**Статус в БД:** `{row['retention_status']}`"
                )
                st.info(f"📩 **Последний тикет:** {row['last_ticket_summary']}")

            with btn_col:
                if st.button("🧠 Сгенерировать план спасения", key=f"gen_{c_id}", use_container_width=True):
                    with st.spinner("GigaChat анализирует клиента..."):
                        st.session_state[f"plan_{c_id}"] = generate_rescue_plan(row.to_dict())

                if row["retention_status"] != "rescue_in_progress":
                    if st.button("✅ Согласовать оффер в БД", key=f"approve_{c_id}", type="primary", use_container_width=True):
                        update_client_status(c_id, "rescue_in_progress")
                        st.rerun()
                else:
                    st.success("Оффер уже в работе!")

            if f"plan_{c_id}" in st.session_state:
                plan = st.session_state[f"plan_{c_id}"]
                st.markdown(f"**🩺 Диагноз GigaChat:** {plan.get('risk_reason')}")
                st.markdown(f"**🎯 Рекомендуемое действие:** {plan.get('action_plan')}")
                st.text_area(
                    f"✉️ Черновик письма для {row['contact_person']} (можно отредактировать перед отправкой):",
                    value=plan.get("email_draft", ""),
                    height=130,
                    key=f"email_{c_id}",
                )