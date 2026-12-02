# Scooter Rebalancing

Прототип для хакатона Introduction to AI в Innopolis University. Задача — распределить самокаты между парковками до следующего периода суток, сократить суммарный пробег фургонов и показать перепланирование при перекрытии дороги.

Алгоритм и симуляция написаны на Python 3.13 в `src/scooter_rebalance/`. Веб-демо в `web/` загружает JSON сценария и решения и работает на HTML, CSS и JavaScript. Тесты `unittest` находятся в `tests/`.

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

## Веб-демо

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

Откройте `http://127.0.0.1:8000` и нажмите «Старт». Встроенный сценарий загружается автоматически. В момент 1,4 минуты дорога перекрывается, в момент 2,4 минуты фургон достигает узла и выбирает объезд. Готовый план — 6,50 км и 7,50 минуты.

Для прогона из бенчмарка загрузите сценарий, созданное решение и журнал объездов вручную. Страницу `web/index.html` можно также открыть напрямую из проводника и выбрать три JSON из `web/demo`. Материалы курса и результаты локальных прогонов хранятся отдельно от отслеживаемых файлов.

## Команда и состояние проекта

Команда — Dior Armani Envelope. Задачи и контекст описаны в [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md) и [NOTES.md](NOTES.md). [Черновик презентации](docs/defense-draft.pdf) и [сценарий защиты](docs/defense-runbook.md) находятся в `docs/`.

Код команды распространяется по [лицензии MIT](LICENSE).
