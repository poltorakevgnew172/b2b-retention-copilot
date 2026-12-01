import os
import json
from dotenv import load_dotenv
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

load_dotenv()
GIGACHAT_CREDENTIALS = os.getenv("GIGACHAT_CREDENTIALS", "").strip()


def _safe_parse_json(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").removeprefix("json").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def generate_rescue_plan(client_row: dict) -> dict:
    """Анализирует профиль клиента через GigaChat и формирует персональный оффер."""
    giga = GigaChat(
        credentials=GIGACHAT_CREDENTIALS,
        scope="GIGACHAT_API_PERS",
        model="GigaChat",
        verify_ssl_certs=False,
    )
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
        messages=[
            Messages(role=MessagesRole.SYSTEM, content=sys_prompt),
            Messages(role=MessagesRole.USER, content=user_data),
        ],
        temperature=0.2,
    )
    response = giga.chat(payload)
    return _safe_parse_json(response.choices[0].message.content)