import os
import psycopg2
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
POSTGRES_DSN = os.getenv("POSTGRES_DSN", "").strip()


def get_db_connection():
    return psycopg2.connect(POSTGRES_DSN)


def init_b2b_database():
    """Создает и наполняет демо-таблицу клиентов в облачном PostgreSQL при первом старте."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'b2b_clients');")
            if not cur.fetchone()[0]:
                cur.execute("""
                    CREATE TABLE b2b_clients (
                        client_id SERIAL PRIMARY KEY,
                        company_name VARCHAR(100),
                        contact_person VARCHAR(100),
                        contact_email VARCHAR(100),
                        plan_name VARCHAR(50),
                        mrr_rub NUMERIC(10, 2),
                        prev_month_actions INT,
                        curr_month_actions INT,
                        last_ticket_summary TEXT,
                        retention_status VARCHAR(30) DEFAULT 'active'
                    );

                    INSERT INTO b2b_clients 
                        (company_name, contact_person, contact_email, plan_name, mrr_rub, prev_month_actions, curr_month_actions, last_ticket_summary) 
                    VALUES
                        ('ООО «Вектор Логистик»', 'Игорь Соколов (CTO)', 'sokolov@vector-log.ru', 'Enterprise', 240000.00, 1450, 310, 'Жалоба: API выгрузки отчетов тормозит в часы пик, команда думает о переходе к конкуренту.'),
                        ('АО «СмартРитейл»', 'Елена Морозова (Head of Ops)', 'e.morozova@smartretail.ru', 'Business', 95000.00, 620, 140, 'Не смогли настроить интеграцию с 1С после обновления, менеджер не ответил за 2 дня.'),
                        ('ПАО «ТехноПром»', 'Дмитрий Волков', 'volkov@tekhnoprom.ru', 'Enterprise', 310000.00, 2100, 2250, 'Всё работает стабильно, запросили счет на продление на год.'),
                        ('ООО «ФинКорп»', 'Анна Белова (CFO)', 'belova@fincorp.ru', 'Business', 110000.00, 480, 95, 'Сотрудники перестали заходить в систему после смены руководителя отдела.'),
                        ('ООО «МедСервис Плюс»', 'Сергей Орлов', 'orlov@medplus.ru', 'Pro', 45000.00, 300, 290, 'Вопрос по добавлению 3 новых пользователей.');
                """)
        conn.commit()


def load_clients_df() -> pd.DataFrame:
    with get_db_connection() as conn:
        return pd.read_sql_query("SELECT * FROM b2b_clients ORDER BY mrr_rub DESC;", conn)


def update_client_status(client_id: int, new_status: str):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE b2b_clients SET retention_status = %s WHERE client_id = %s;",
                (new_status, client_id),
            )
        conn.commit()