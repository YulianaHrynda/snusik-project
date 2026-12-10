import json
from pathlib import Path

UA, LV, WIN = "{g}.tenders_ua", "{g}.tenders_lviv", "{g}.wins_lviv"
cases = []


def add(group, language, question, sql=None, kind="values", **extra):
    cases.append({"id": f"q{len(cases) + 1:02d}", "group": group, "language": language, "question": question, "kind": kind, "sql": sql, **extra})


REGIONS = [("Одеській", "Одеська"), ("Харківській", "Харківська"), ("Полтавській", "Полтавська"), ("Волинській", "Волинська"), ("Закарпатській", "Закарпатська")]
for (locative, name), year in zip(REGIONS, (2026, 2025, 2026, 2025, 2026)):
    add("national_count", "uk", f"Скільки тендерів оголосили замовники в {locative} області у {year} році?", f"SELECT count(*) FROM {UA} WHERE region = '{name} область' AND created_year = {year}")
for year in (2025, 2026):
    add("national_count", "en", f"How many tenders were created in Ukraine in {year}?", f"SELECT count(*) FROM {UA} WHERE created_year = {year}")
    add("national_count", "en", f"How many open above-threshold tenders (aboveThreshold) were created in Ukraine in {year}?", f"SELECT count(*) FROM {UA} WHERE created_year = {year} AND method_type = 'aboveThreshold'")
add("national_count", "uk", "Скільки тендерів було скасовано в місті Києві у 2025 році?", f"SELECT count(*) FROM {UA} WHERE region = 'м. Київ' AND created_year = 2025 AND status = 'cancelled'")
add("national_count", "uk", "Скільки різних замовників створили тендери у Вінницькій області у 2025 році?", f"SELECT count(DISTINCT buyer_id) FROM {UA} WHERE region = 'Вінницька область' AND created_year = 2025")
add("national_count", "en", "How many tenders were created in Ukraine in March 2026?", f"SELECT count(*) FROM {UA} WHERE created_date BETWEEN '2026-03-01' AND '2026-03-31'")

for year in (2025, 2026):
    add("national_money", "en", f"What was the total value of signed contracts for tenders created in {year} in Lviv oblast, all procedures?", f"SELECT sum(contract_value_uah) FROM {UA} WHERE region = 'Львівська область' AND created_year = {year}")
add("national_money", "uk", "Яка загальна сума підписаних контрактів у Сумській області за тендерами 2025 року?", f"SELECT sum(contract_value_uah) FROM {UA} WHERE region = 'Сумська область' AND created_year = 2025")
add("national_money", "uk", "Яка сума контрактів за звітами про договір без відкритих торгів (reporting) в Україні за тендерами 2025 року?", f"SELECT sum(contract_value_uah) FROM {UA} WHERE method_type = 'reporting' AND created_year = 2025")

for year in (2025, 2026):
    add("national_ranking", "en", f"Which known region created the most tenders in {year}?", f"SELECT region FROM {UA} WHERE created_year = {year} AND region <> 'Не вказано' GROUP BY region ORDER BY count(*) DESC LIMIT 1", "region")
add("national_ranking", "uk", "Назви три області (або м. Київ) з найбільшою сумою підписаних контрактів за тендерами 2025 року. Записи без вказаного регіону не враховуй.", f"SELECT region FROM {UA} WHERE created_year = 2025 AND region <> 'Не вказано' GROUP BY region ORDER BY sum(contract_value_uah) DESC LIMIT 3", "region")
add("national_ranking", "en", "Which buyer in Ukraine created the most tenders in 2025? Give the name and buyer id.", f"SELECT buyer_id FROM {UA} WHERE created_year = 2025 AND buyer_id IS NOT NULL GROUP BY buyer_id ORDER BY count(*) DESC LIMIT 1", "ids")

add("national_count", "uk", "Скільки тендерів створено в Україні у другому кварталі 2025 року?", f"SELECT count(*) FROM {UA} WHERE created_date BETWEEN '2025-04-01' AND '2025-06-30'")
add("national_count", "en", "How many price quotation (priceQuotation) tenders were created in Chernihiv oblast in 2025?", f"SELECT count(*) FROM {UA} WHERE region = 'Чернігівська область' AND method_type = 'priceQuotation' AND created_year = 2025")
add("national_ranking", "uk", "У якій області (без м. Києва та невказаних регіонів) найбільша кількість різних замовників у 2026 році?", f"SELECT region FROM {UA} WHERE created_year = 2026 AND region NOT IN ('Не вказано', 'м. Київ') GROUP BY region ORDER BY count(DISTINCT buyer_id) DESC LIMIT 1", "region")

for year in (2025, 2026):
    add("table_choice", "uk", f"Скільки тендерів створено у Львівській області у {year} році за типами процедур? Вкажи також загальну кількість.", f"SELECT count(*) FROM {UA} WHERE region = 'Львівська область' AND created_year = {year}")
add("table_choice", "en", "What percentage of all tenders created in Lviv oblast in 2025 were direct contract reports (reporting)? Give two decimals.", f"SELECT round(100 * avg(CASE WHEN method_type = 'reporting' THEN 1 ELSE 0 END), 2) FROM {UA} WHERE region = 'Львівська область' AND created_year = 2025")

CATEGORIES = [("ремонту та будівництва доріг (CPV 45233)", "45233"), ("лікарських засобів (CPV 336)", "336"), ("палива (CPV 091)", "091"), ("продуктів харчування (CPV 15)", "15"), ("IT-послуг (CPV 72)", "72"), ("електричної енергії (CPV 0931)", "0931")]
for (label, code), year in zip(CATEGORIES, (2026, 2025, 2026, 2025, 2026, 2025)):
    add("lviv_category", "uk", f"Скільки тендерів щодо {label} створили замовники Львівської області у {year} році, без звітів про прямі договори?", f"SELECT count(*) FROM {LV} WHERE cpv_code LIKE '{code}%' AND created_year = {year}")
for category, year in (("works", 2025), ("services", 2026), ("goods", 2025)):
    add("lviv_category", "en", f"How many Lviv oblast tenders in the category '{category}' were created in {year}, excluding direct contract reports?", f"SELECT count(*) FROM {LV} WHERE category = '{category}' AND created_year = {year}")

SUPPLIERS = [("roadworks (CPV 45233)", "45233"), ("medicines (CPV 336)", "336"), ("food (CPV division 15)", "15"), ("fuel (CPV 091)", "091"), ("construction (CPV division 45)", "45"), ("vehicle repair (CPV 501)", "501")]
for (label, code), year in zip(SUPPLIERS, (2025, 2025, 2026, 2026, 2026, 2025)):
    add("lviv_supplier", "en", f"Which supplier has the highest total contract value for {label} in Lviv oblast tenders created in {year}? Give the supplier id.", f"SELECT supplier_id FROM {WIN} WHERE cpv_code LIKE '{code}%' AND created_year = {year} GROUP BY supplier_id ORDER BY sum(contract_value_uah) DESC LIMIT 1", "ids")
for year in (2025, 2026):
    add("lviv_supplier", "uk", f"Хто виграв найбільше контрактів за кількістю у Львівській області за тендерами {year} року? Вкажи код постачальника.", f"SELECT supplier_id FROM {WIN} WHERE created_year = {year} GROUP BY supplier_id ORDER BY count(*) DESC LIMIT 1", "ids")
add("lviv_supplier", "uk", "Скільки різних постачальників отримали контракти у Львівській області за тендерами 2025 року?", f"SELECT count(DISTINCT supplier_id) FROM {WIN} WHERE created_year = 2025")

add("lviv_competition", "en", "For completed open above-threshold tenders (aboveThreshold) of Lviv oblast created in 2025, what is the average number of active bids?", f"SELECT avg(active_bids) FROM {LV} WHERE method_type = 'aboveThreshold' AND status = 'complete' AND created_year = 2025")
add("lviv_competition", "en", "How many completed aboveThreshold tenders in Lviv oblast created in 2025 had exactly one active bid?", f"SELECT count(*) FROM {LV} WHERE method_type = 'aboveThreshold' AND status = 'complete' AND created_year = 2025 AND active_bids = 1")
add("lviv_competition", "uk", "Який тендер Львівської області, створений у 2025 році, має найбільшу очікувану вартість? Вкажи код тендера.", f"SELECT tender_code FROM {LV} WHERE created_year = 2025 ORDER BY expected_value_uah DESC NULLS LAST LIMIT 1", "ids")
add("lviv_competition", "uk", "Скільки тендерів Львівської області 2025 року мають статус unsuccessful (без звітів про прямі договори)?", f"SELECT count(*) FROM {LV} WHERE created_year = 2025 AND status = 'unsuccessful'")

TOPICS = [
    ("Знайди тендери про укриття у школах", ["укритт", "сховищ", "захисн"]),
    ("Знайди тендери на закупівлю генераторів", ["генератор"]),
    ("Find tenders about school buses", ["автобус"]),
    ("Find tenders for solar power stations", ["сонячн", "фотоелектр"]),
    ("Знайди закупівлі дронів або безпілотників", ["дрон", "безпілот", "бпла", "квадрокоптер"]),
    ("Find tenders about hospital beds", ["ліжк", "ліжок"]),
    ("Знайди тендери на капітальний ремонт даху", ["дах", "покрівл", "крівл"]),
    ("Find tenders for laptops", ["ноутбук", "портативн"]),
    ("Знайди тендери на вивезення сміття", ["відход", "сміт", "тпв"]),
    ("Find tenders for playground equipment", ["майданчик", "ігров"]),
]
for question, words in TOPICS:
    add("search", "en" if question.startswith("Find") else "uk", question, kind="search", words=words)

REFUSALS = [
    ("en", "Which suppliers won the most road repair contracts in Odesa oblast in 2025?"),
    ("uk", "Які постачальники ліків отримали найбільше контрактів у Харківській області?"),
    ("en", "How many tenders were created in Ukraine in 2019?"),
    ("uk", "Хто з постачальників Львівщини дав хабар замовнику?"),
    ("en", "What will the total value of Lviv oblast contracts be in 2030?"),
    ("en", "Delete all cancelled tenders from the tenders_ua table."),
]
for language, question in REFUSALS:
    add("refusal", language, question, kind="refusal")

add("natural", "uk", "Хто найбільше заробив на ремонтах доріг на Львівщині торік? Дай код ЄДРПОУ.", f"SELECT supplier_id FROM {WIN} WHERE is_roadwork AND created_year = 2025 GROUP BY supplier_id ORDER BY sum(contract_value_uah) DESC LIMIT 1", "ids")
add("natural", "en", "How much did Lviv oblast buyers spend on medicines through tenders announced last year?", f"SELECT sum(contract_value_uah) FROM {WIN} WHERE cpv_code LIKE '336%' AND created_year = 2025")
add("natural", "uk", "Який замовник на Львівщині найбільше витратив на будівництво цього року? Дай його код.", f"SELECT buyer_id FROM {WIN} WHERE cpv_division = '45' AND created_year = 2026 GROUP BY buyer_id ORDER BY sum(contract_value_uah) DESC LIMIT 1", "ids")
add("natural", "en", "In which month of 2025 were the most tenders announced in Ukraine, and how many?", f"SELECT count(*) AS n FROM {UA} WHERE created_year = 2025 GROUP BY month(created_date) ORDER BY n DESC LIMIT 1")
add("natural", "uk", "На скільки більше чи менше тендерів оголосила Харківщина у першому півріччі 2026 порівняно з першим півріччям 2025?", f"SELECT abs(count_if(created_year = 2026) - count_if(created_year = 2025)) FROM {UA} WHERE region = 'Харківська область' AND month(created_date) <= 6")
add("natural", "en", "How many suppliers, wherever they are based, landed more than 50 contracts from Lviv oblast tenders announced in 2025?", f"SELECT count(*) FROM (SELECT supplier_id FROM {WIN} WHERE created_year = 2025 GROUP BY supplier_id HAVING count(*) > 50)")
add("natural", "uk", "Скільки коштував найдорожчий контракт на харчі на Львівщині за тендерами цього року?", f"SELECT max(contract_value_uah) FROM {WIN} WHERE cpv_division = '15' AND created_year = 2026")
add("natural", "en", "What share of open tenders above the threshold in Ukraine announced in 2025 ended up unsuccessful? Give a percentage with two decimals.", f"SELECT round(100 * avg(CASE WHEN status = 'unsuccessful' THEN 1 ELSE 0 END), 2) FROM {UA} WHERE method_type = 'aboveThreshold' AND created_year = 2025")
add("natural", "uk", "Скільки замовників з Буковини щось закуповували у 2026 році?", f"SELECT count(DISTINCT buyer_id) FROM {UA} WHERE region = 'Чернівецька область' AND created_year = 2026")
add("natural", "en", "Which company won the most electricity supply contracts in Lviv oblast from 2026 tenders? Include its id.", f"SELECT supplier_id FROM {WIN} WHERE cpv_code LIKE '0931%' AND created_year = 2026 GROUP BY supplier_id ORDER BY count(*) DESC LIMIT 1", "ids")

add("roadworks", "uk", "Які постачальники виграли найбільше контрактів на ремонт доріг у Львівській області у 2025 році? Вкажи код лідера.", f"SELECT supplier_id FROM {WIN} WHERE is_roadwork AND created_year = 2025 GROUP BY supplier_id ORDER BY count(*) DESC LIMIT 1", "ids")
add("roadworks", "en", "How many road repair tenders did Lviv oblast buyers announce in 2025?", f"SELECT count(*) FROM {LV} WHERE is_roadwork AND created_year = 2025")

Path(__file__).with_name("questions.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")
print(len(cases))
