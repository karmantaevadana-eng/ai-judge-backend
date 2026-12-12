"""Citation-grounded answer composer.

Production idea: send the retrieved passages to an LLM with a constrained prompt
(answer only from the context, cite every claim, abstain if context is not
enough). This template version is the safe baseline: every statement maps to a
retrieved article, and the system abstains when relevance is low.
To plug in an LLM, replace `compose_answer` but keep its output shape.
"""
import secrets

from ..db import now_iso

SHORT_SOURCE = {
    "labor-code": "Labour Code RK",
    "civil-code": "Civil Code RK",
    "consumer-law": "Consumer Rights Law RK",
    "personal-data-law": "Personal Data Law RK",
}

# area -> lang -> (summary template with {a}, steps)
T = {
    "en": {
        "labor": ("Your situation concerns labour relations. Based on {a}, the employer must follow the grounds and procedure set by the Labour Code, and all amounts due to you must be paid in full and on time.",
                  ["Collect your employment contract, the employer's order and any payslips or bank statements.",
                   "Send the employer a written claim and keep a copy with the date of receipt.",
                   "If the issue is not resolved, apply to the conciliation commission or the state labour inspection.",
                   "As a last step, file a claim in court within the time limits set by law."]),
        "civil": ("Your situation concerns a civil-law contract. According to {a}, obligations must be performed properly and a party may not refuse them unilaterally unless the law or the contract allows it.",
                  ["Re-read the contract and find the clauses about payment, deposit and termination.",
                   "Gather evidence: receipts, messages, photos of the property.",
                   "Send a written claim to the other party proposing a deadline for resolution.",
                   "If there is no answer, you may apply to court to protect your rights."]),
        "consumer": ("Your situation concerns consumer rights. Under {a}, if a product has defects you may choose replacement, a price reduction, free repair or a refund.",
                     ["Keep the receipt, packaging and warranty card.",
                      "Submit a written claim to the seller, stating which remedy you choose.",
                      "If the seller refuses, contact the consumer protection authority.",
                      "You may also go to court and claim a penalty for delay."]),
        "personal_data": ("Your situation concerns personal data. According to {a}, data may be collected and processed only with your consent and only to the extent necessary.",
                          ["Ask the organisation in writing what data about you is processed and on what basis.",
                           "Withdraw consent or demand deletion of unnecessary data.",
                           "If the violation continues, file a complaint with the authorised body."]),
    },
    "ru": {
        "labor": ("Ваша ситуация относится к трудовым отношениям. Согласно {a}, работодатель обязан соблюдать основания и порядок, установленные Трудовым кодексом, а все причитающиеся выплаты должны быть произведены полностью и в срок.",
                  ["Соберите трудовой договор, приказ работодателя, расчётные листы или выписки.",
                   "Направьте работодателю письменную претензию и сохраните копию с отметкой о получении.",
                   "Если вопрос не решён — обратитесь в согласительную комиссию или в трудовую инспекцию.",
                   "В крайнем случае подайте иск в суд в установленные законом сроки."]),
        "civil": ("Ваша ситуация связана с гражданско-правовым договором. Согласно {a}, обязательства должны исполняться надлежащим образом, односторонний отказ не допускается, если иное не предусмотрено законом или договором.",
                  ["Перечитайте договор: условия об оплате, залоге и расторжении.",
                   "Соберите доказательства: квитанции, переписку, фото.",
                   "Направьте другой стороне письменную претензию со сроком ответа.",
                   "При отсутствии ответа обратитесь в суд за защитой прав."]),
        "consumer": ("Ваша ситуация касается прав потребителя. Согласно {a}, при обнаружении недостатков вы вправе выбрать замену товара, уменьшение цены, бесплатный ремонт или возврат денег.",
                     ["Сохраните чек, упаковку и гарантийный талон.",
                      "Подайте продавцу письменную претензию с выбранным требованием.",
                      "При отказе обратитесь в орган по защите прав потребителей.",
                      "Также можно обратиться в суд и взыскать неустойку."]),
        "personal_data": ("Ваша ситуация касается персональных данных. Согласно {a}, данные собираются и обрабатываются только с вашего согласия и в необходимом объёме.",
                          ["Запросите письменно, какие ваши данные обрабатываются и на каком основании.",
                           "Отзовите согласие или потребуйте удалить лишние данные.",
                           "При продолжении нарушения подайте жалобу в уполномоченный орган."]),
    },
    "kk": {
        "labor": ("Сіздің жағдайыңыз еңбек қатынастарына қатысты. {a} сәйкес жұмыс беруші Еңбек кодексінде белгіленген негіздер мен тәртіпті сақтауға міндетті, ал тиесілі төлемдердің барлығы толық әрі уақытында төленуі тиіс.",
                  ["Еңбек шартын, жұмыс берушінің бұйрығын және жалақы туралы құжаттарды жинаңыз.",
                   "Жұмыс берушіге жазбаша талап жіберіп, көшірмесін сақтаңыз.",
                   "Мәселе шешілмесе, келісім комиссиясына немесе еңбек инспекциясына жүгініңіз.",
                   "Соңғы қадам ретінде заңда белгіленген мерзімде сотқа талап арыз беріңіз."]),
        "civil": ("Сіздің жағдайыңыз азаматтық-құқықтық шартқа қатысты. {a} сәйкес міндеттемелер тиісінше орындалуы керек және біржақты бас тартуға жол берілмейді.",
                  ["Шарттағы төлем, кепіл және бұзу туралы талаптарды қайта оқыңыз.",
                   "Дәлелдерді жинаңыз: түбіртектер, хат алмасу, фотосуреттер.",
                   "Екінші тарапқа жауап беру мерзімі көрсетілген жазбаша талап жіберіңіз.",
                   "Жауап болмаса, құқықтарыңызды қорғау үшін сотқа жүгініңіз."]),
        "consumer": ("Сіздің жағдайыңыз тұтынушы құқықтарына қатысты. {a} сәйкес тауарда ақау болса, ауыстыруды, бағаны төмендетуді, тегін жөндеуді немесе ақшаны қайтаруды таңдай аласыз.",
                     ["Чекті, қорапты және кепілдік талонын сақтаңыз.",
                      "Сатушыға таңдаған талабыңызбен жазбаша талап беріңіз.",
                      "Бас тартса, тұтынушылар құқықтарын қорғау органына жүгініңіз.",
                      "Сондай-ақ сотқа жүгініп, тұрақсыздық айыбын өндіріп алуға болады."]),
        "personal_data": ("Сіздің жағдайыңыз дербес деректерге қатысты. {a} сәйкес деректер тек сіздің келісіміңізбен және қажетті көлемде жиналады.",
                          ["Қандай деректеріңіз қай негізде өңделетінін жазбаша сұраңыз.",
                           "Келісімді кері қайтарып алыңыз немесе артық деректерді жоюды талап етіңіз.",
                           "Бұзушылық жалғасса, уәкілетті органға шағым беріңіз."]),
    },
}

MODEL_VERSION = "ai-judge-rag-1.0 (template, T=0.1)"


def short_source(source_id: str) -> str:
    return SHORT_SOURCE.get(source_id, source_id)


def compose_answer(outcome: dict, lang: str) -> dict:
    base = {"id": f"res-{secrets.token_hex(4)}", "modelVersion": MODEL_VERSION, "generatedAt": now_iso()}
    if outcome["insufficient"] or outcome["area"] == "unknown":
        return {**base, "summary": "", "steps": [], "citations": outcome["citations"],
                "insufficientContext": True, "confidence": outcome["topScore"]}
    used = [c for c in outcome["citations"] if c["chunk"]["area"] == outcome["area"]][:3]
    arts = ", ".join(f'{c["chunk"]["article"]} [{short_source(c["chunk"]["sourceId"])}]' for c in used)
    summary, steps = T.get(lang, T["en"])[outcome["area"]]
    return {**base, "summary": summary.format(a=arts), "steps": steps, "citations": used,
            "insufficientContext": False, "confidence": min(0.97, 0.55 + outcome["topScore"] / 2)}


_FOLLOW = {
    "en": {"deadline": "Time limits depend on the type of dispute. Check the procedural articles and do not delay your written claim. A specialist can confirm the exact deadline.",
           "doc": "Yes — written evidence (contract, orders, receipts, correspondence) strengthens your position. You can attach it to this request.",
           "generic": "Based on {art}, the answer above still applies. For a binding conclusion, request a specialist review.",
           "src": "the cited sources",
           "none": "I cannot answer this reliably from the verified sources. Please consult a qualified lawyer."},
    "ru": {"deadline": "Сроки зависят от вида спора. Проверьте процессуальные статьи и не откладывайте письменную претензию. Точный срок подтвердит юрист.",
           "doc": "Да — письменные доказательства (договор, приказы, чеки, переписка) усиливают вашу позицию. Их можно прикрепить к этому запросу.",
           "generic": "Исходя из {art}, разъяснение выше остаётся актуальным. Для окончательного вывода передайте запрос юристу.",
           "src": "указанных источников",
           "none": "Не могу надёжно ответить на основе проверенных источников. Обратитесь к квалифицированному юристу."},
    "kk": {"deadline": "Мерзімдер дау түріне байланысты. Іс жүргізу баптарын тексеріп, жазбаша талапты кешіктірмеңіз. Нақты мерзімді заңгер растайды.",
           "doc": "Иә — жазбаша дәлелдер (шарт, бұйрықтар, чектер, хаттар) ұстанымыңызды күшейтеді. Оларды осы сұрауға тіркеуге болады.",
           "generic": "{art} негізінде жоғарыдағы түсініктеме өзекті. Түпкілікті қорытынды үшін заңгерге жіберіңіз.",
           "src": "Көрсетілген көздер",
           "none": "Тексерілген көздер негізінде сенімді жауап бере алмаймын. Білікті заңгерге жүгініңіз."},
}


def follow_up_answer(question: str, result: dict | None, lang: str) -> str:
    import re

    m = _FOLLOW.get(lang, _FOLLOW["en"])
    if not result or result.get("insufficientContext"):
        return m["none"]
    q = question.lower()
    if re.search(r"(срок|deadline|when|мерзім|time limit|сколько дней)", q):
        return m["deadline"]
    if re.search(r"(document|evidence|доказ|документ|құжат|дәлел)", q):
        return m["doc"]
    cites = result.get("citations") or []
    art = f'{cites[0]["chunk"]["article"]} — {cites[0]["chunk"]["heading"]}' if cites else m["src"]
    return m["generic"].format(art=art)
