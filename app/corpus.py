"""Demo legal corpus (article-level chunks), same data as the frontend demo.

IMPORTANT: texts are short PARAPHRASED excerpts for the prototype. In production
load the official texts from Adilet (adilet.zan.kz) and re-index. Verify article
numbers against the current official text before real use.
"""

LABOR = "Labour Code of the Republic of Kazakhstan (No. 414-V, 23.11.2015)"
CIVIL = "Civil Code of the Republic of Kazakhstan"
CONSUMER = 'Law of the RK "On Protection of Consumer Rights" (No. 274-IV, 04.05.2010)'
PDATA = 'Law of the RK "On Personal Data and Their Protection" (No. 94-V, 21.05.2013)'
ADILET = "https://adilet.zan.kz/"


def _c(id, source_id, title, area, article, heading, text, date, keywords):
    return {
        "id": id, "sourceId": source_id, "sourceTitle": title, "area": area,
        "article": article, "heading": heading, "text": text, "url": ADILET,
        "effectiveDate": date, "keywords": keywords,
    }


CORPUS = [
    _c("lc-52", "labor-code", LABOR, "labor", "Art. 52",
       "Termination of an employment contract at the initiative of the employer",
       "An employer may terminate an employment contract only on the grounds listed in the Code, for example liquidation of the employer, staff reduction, the employee's inconsistency with the position, or a gross breach of labour duties. The grounds must be documented in an act of the employer, and the employee must be notified in the manner and within the terms set by the Code.",
       "2016-01-01",
       ["dismissal", "fired", "termination", "employer", "initiative", "contract", "staff reduction", "уволили", "увольнение", "жұмыстан шығару"]),
    _c("lc-68", "labor-code", LABOR, "labor", "Art. 68", "Normal duration of working time",
       "The normal duration of working time may not exceed forty hours per week. Reduced working time applies to certain categories of employees, such as minors and persons working in harmful conditions.",
       "2016-01-01",
       ["working hours", "40 hours", "week", "schedule", "рабочее время", "часы", "жұмыс уақыты"]),
    _c("lc-77", "labor-code", LABOR, "labor", "Art. 77", "Overtime work",
       "Overtime work is allowed with the written consent of the employee and within the limits established by the Code per day, per month and per year. Overtime must be recorded by the employer and compensated at an increased rate.",
       "2016-01-01",
       ["overtime", "extra hours", "late", "weekend work", "сверхурочно", "переработка", "үстеме жұмыс"]),
    _c("lc-88", "labor-code", LABOR, "labor", "Art. 88", "Annual paid labour leave",
       "Employees are granted annual paid labour leave with retention of their workplace and average earnings. The basic leave lasts not less than twenty-four calendar days; additional leave may be provided by law, agreements or the employment contract.",
       "2016-01-01",
       ["vacation", "leave", "holiday", "24 days", "отпуск", "демалыс"]),
    _c("lc-113", "labor-code", LABOR, "labor", "Art. 113", "Procedure, place and terms of wage payment",
       "Wages are paid in money at least once a month, no later than the date fixed in the employment or collective contract. On termination of the employment contract, all amounts due to the employee, including compensation for unused leave, must be paid in full.",
       "2016-01-01",
       ["salary", "wage", "not paid", "delay", "payment", "money", "unpaid", "compensation", "зарплата", "не платят", "выплачивают", "выплата", "задержка", "работодатель", "жалақы", "төлемейді"]),
    _c("lc-159", "labor-code", LABOR, "labor", "Art. 159", "Bodies considering individual labour disputes",
       "Individual labour disputes are considered by conciliation commissions and, for unresolved issues or where the law permits, by the courts. An employee may also apply to the state labour inspection to report a violation of labour legislation.",
       "2016-01-01",
       ["dispute", "court", "complaint", "inspection", "conciliation", "спор", "суд", "жалоба", "дау", "сот"]),
    _c("cc-9", "civil-code", CIVIL + " (General Part)", "civil", "Art. 9", "Protection of civil rights",
       "Civil rights are protected by a court and in other ways provided by law, including recognition of the right, restoration of the situation that existed before the violation, compensation for losses and recovery of a penalty.",
       "1995-03-01",
       ["rights", "protection", "compensation", "losses", "damages", "защита прав", "убытки", "құқық қорғау"]),
    _c("cc-272", "civil-code", CIVIL + " (General Part)", "civil", "Art. 272", "General provisions on performance of obligations",
       "An obligation must be performed properly, in accordance with its terms and the requirements of legislation. A unilateral refusal to perform an obligation is not allowed, except in cases provided by law or the contract.",
       "1995-03-01",
       ["contract", "obligation", "breach", "refused", "договор", "обязательство", "шарт", "міндеттеме"]),
    _c("cc-540", "civil-code", CIVIL + " (Special Part)", "civil", "Art. 540", "Property lease (rent) contract",
       "Under a property lease contract the lessor undertakes to provide the lessee with property for temporary possession and use for a fee. The rights and duties of the parties, including the return of a deposit and the condition of the property, are determined by the contract and the Code.",
       "1999-07-01",
       ["rent", "lease", "apartment", "landlord", "tenant", "deposit", "аренда", "квартира", "арендодатель", "залог", "жалға алу", "пәтер"]),
    _c("cp-15", "consumer-law", CONSUMER, "consumer", "Art. 15", "Exchange or return of goods of proper quality",
       "A consumer may exchange or return non-food goods of proper quality within the period set by law if the goods were not used, their presentation and labels are preserved and there is a document confirming the purchase. Certain categories of goods are excluded by the Government list.",
       "2010-07-04",
       ["return", "exchange", "shop", "store", "receipt", "вернуть", "обмен", "магазин", "чек", "қайтару", "дүкен"]),
    _c("cp-30", "consumer-law", CONSUMER, "consumer", "Art. 30", "Rights of the consumer when goods of improper quality are sold",
       "If defects are found in goods, the consumer may demand, at their choice, replacement with goods of proper quality, a proportionate price reduction, free elimination of defects, or termination of the contract and a refund of the price paid.",
       "2010-07-04",
       ["defect", "broken", "faulty", "refund", "warranty", "phone", "брак", "сломался", "возврат денег", "гарантия", "ақау", "сынған"]),
    _c("pd-7", "personal-data-law", PDATA, "personal_data", "Art. 7", "Collection and processing of personal data",
       "Personal data are collected and processed with the consent of the subject or their legal representative, except in cases provided by law. The owner or operator must process only the data necessary for the declared purpose.",
       "2013-11-25",
       ["personal data", "consent", "privacy", "leak", "персональные данные", "согласие", "дербес деректер"]),
]
