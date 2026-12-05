# Результаты исследования

Расчёт, использованный в редакции v22. Обозначения таблиц и рисунков ниже относятся к этой редакции. Для новой редакции можно выбрать другие иллюстрации и изменить их порядок. Исследовательские данные доступны по постоянным ссылкам.

## Численные результаты

| Данные | Зафиксированное значение | Источник |
|---|---:|---|
| Документальные единицы, последовательности, токены | 2 105 · 235 433 · 5 220 742 | [Корпус](data/summary.json) |
| Целевые леммы, словарь представительной модели, пары полного словаря | 23 · 17 932 · 160 769 346 | [Леммы](data/target_lemmas_final.csv), [фоновое распределение](results/01_main_analysis/cosine_background.csv) |
| P95 | 0,489694 | [Точное значение и параметры](results/01_main_analysis/manifest.json) |
| Сеть P95 | 288 узлов, 1 594 ребра, 10 сообществ без изолятов | [Структура](results/01_main_analysis/network_structure.csv), [разбиения](results/01_main_analysis/partition_summary.csv) |
| Сеть Union k-NN | k = 8, 288 узлов, 1 552 ребра, 11 сообществ | [Структура](results/01_main_analysis/network_structure.csv), [разбиения](results/01_main_analysis/partition_summary.csv) |
| Проверка устойчивости | 24 конфигурации × 50 разбиений = 1 200 разбиений | [Конфигурации](results/02_robustness/network_summary.csv), [параметры](results/02_robustness/manifest.json) |
| Исторические контексты | 247 направленных запросов, 1 320 восстановленных контекстов | [Манифест](results/03_historical_contexts/manifest.json) |

## Таблицы статьи

| Таблица | Файлы и способ получения |
|---|---|
| 1. Целевые леммы | [Итоговый список с основаниями отбора](data/target_lemmas_final.csv). |
| 2. Частотность | [Частоты](results/03_historical_contexts/target_frequencies.csv). Для каждой леммы приведены count, per_10000 и documents. |
| 3. Характеристики двух сетей | [Структура](results/01_main_analysis/network_structure.csv), [сводка разбиений](results/01_main_analysis/partition_summary.csv). Плотность умножена на 100. |
| 4. Состав сообществ | [Список P95](results/01_main_analysis/p95/community_list.csv), [список Union k-NN](results/01_main_analysis/knn/community_list.csv). Сообщества сопоставляются по целевым леммам. Размер включает все леммы сообщества. |
| 5. Избранные пары | [Сходство в представительной модели](results/01_main_analysis/target_pairs.csv), [среднее по 10 моделям](results/02_robustness/training_cosine_summary.csv), [совместная принадлежность](results/02_robustness/training_co_membership_summary.csv). Ключ — пара лемм. Для P95 и Union k-NN приводится 100 × mean_fraction по соответствующему типу сети. |
| 6. Сочетаемость у Кассиодора и Беды | [Сочетаемость по группам чтения](results/03_historical_contexts/collocations_by_reading_group.csv). Строки gens с маркерами populus и rex для Cassiodorus_Psalterium, Cassiodorus_Variae, Bede_selected_exegesis и Bede_Historia_ecclesiastica. Число и доля совпадений в окне ±5 токенов взяты из window_hits и window_fraction, частота маркера — из marker_per_10000. |

## Данные для рисунков

| Рисунок в v22 | Сюжет | Данные |
|---|---|---|
| 1 | Обзор двух сетей | [P95](results/01_main_analysis/p95/), [Union k-NN](results/01_main_analysis/knn/). В каждой папке edges.csv задаёт рёбра, communities.csv — состав разбиения. |
| 2 | Сообщество populus (P95) | [Принадлежность к сообществам](results/01_main_analysis/p95/communities.csv), [рёбра P95](results/01_main_analysis/p95/edges.csv). Внутри сообщества 34 узла и 108 рёбер. |
| 3 | Локальные сети populus и plebs | Панель а — [populus](results/01_main_analysis/local_networks/populus/), панель б — [plebs](results/01_main_analysis/local_networks/plebs/). |
| 4 | Локальные сети gens и natio | Панель а — [gens](results/01_main_analysis/local_networks/gens/), панель б — [natio](results/01_main_analysis/local_networks/natio/). |
| 5 | Локальная сеть ecclesia | [Узлы и рёбра](results/01_main_analysis/local_networks/ecclesia/). |
| 6 | Сообщество societas–fides (P95) | [Принадлежность к сообществам](results/01_main_analysis/p95/communities.csv), [рёбра P95](results/01_main_analysis/p95/edges.csv). Внутри сообщества 29 узлов и 62 ребра. |

[Исследовательские графики](figures/main_analysis/) доступны для просмотра. Для редакционной работы [ноутбук 04](notebooks/04_article_figures.ipynb) создаёт локальный каталог всех изображений с реестром figure_index.csv. Отобранные панели и макеты рукописи хранятся отдельно.

## Проверка и происхождение

Команда `python scripts/verify_results.py` из корня проекта сверяет состав трёх каталогов и SHA-256 каждого файла с исходным манифестом. [Идентификаторы исходных расчётов и контрольные суммы манифестов](docs/VALIDATION.md).
