# Scooter Rebalancing

Прототип для хакатона Introduction to AI в Innopolis University. Задача — распределить самокаты между парковками до следующего периода суток, сократить суммарный пробег фургонов и показать перепланирование при перекрытии дороги.

Алгоритм и симуляция будут на Python 3.13 в `src/scooter_rebalance/`. Веб-демо в `web/` будет использовать HTML, CSS и JavaScript и загружать JSON сценария и решения. Тесты `unittest` находятся в `tests/`.

## Быстрый старт

Из корня репозитория выполните команды в PowerShell.

```powershell
$env:PYTHONPATH = 'src'
python -m compileall -q src
python -m unittest discover -s tests -v
```

Для запуска на сценарии из материалов курса распакуйте архив в корень проекта и выполните команды.

```powershell
tar -xf benchmarks_v2.zip
python -m scooter_rebalance benchmarks_v2/cases/edge_closure_detour.json --output results/detour.solution.json --reroutes results/detour.reroutes.json --report results/detour.report.json
python benchmarks_v2/benchmark.py evaluate benchmarks_v2/cases/edge_closure_detour.json results/detour.solution.json
```

В `solution.json` записаны остановки и пройденные рёбра. `reroutes.json` содержит журнал объездов, а `report.json` — времена, пробег и подробные маршрутные листы.

Пакетная проверка `python -m scooter_rebalance.benchmarks benchmarks_v2` создаёт `results/comparison.csv` и `results/summary.json`. Параметр `--pattern 'edge_*'` запускает только девять контрольных случаев. Итоги опубликованного набора приведены в [сводке](docs/benchmark-results.md).

Если у вас есть материалы курса, предоставленный файл `vizualizator.html` можно открыть в браузере уже сейчас. Он принимает JSON из набора `benchmarks_v2` и JSON решения. Материалы курса и результаты локальных прогонов хранятся отдельно от отслеживаемых файлов.

## Команда и состояние проекта

Команда — Dior Armani Envelope. Задачи и контекст описаны в [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md) и [NOTES.md](NOTES.md).

Код команды распространяется по [лицензии MIT](LICENSE).
