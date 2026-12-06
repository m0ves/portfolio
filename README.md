# Евгений Молдованов

## Инженерная автоматизация и веб-проекты

Здесь собраны проекты с исходным кодом, демонстрационными материалами и описанием того, что проверено.

### Параметрический генератор баков

Один Python/CadQuery-скрипт и два JSON: корпуса **740 × 345 × 470 мм** и **880 × 500 × 245 мм**, разная толщина стенки и положение фланца. Результат экспортируется в STEP. Геометрия проверена в CadQuery и FreeCAD; открытие исходных STEP в КОМПАС‑3D проверено автором проекта.

[![Сравнение двух вариантов бака](engineering/parametric-tank-generator/assets/comparison.jpg)](engineering/parametric-tank-generator/README.md)

**[Описание и запуск](engineering/parametric-tank-generator/README.md)** · **[Python](engineering/parametric-tank-generator/generate.py)** · **[STEP: высокий](engineering/parametric-tank-generator/examples/step/tall.step)** · **[STEP: широкий](engineering/parametric-tank-generator/examples/step/wide.step)** · **[Проверки](engineering/parametric-tank-generator/verification/README.md)**

Кейс демонстрирует параметрическое построение CAD-геометрии. Расчёты прочности, герметичности и производственная документация в него не входят.

### Веб-проекты

| Проект | Описание | Исходники |
| --- | --- | --- |
| NutriFit | Лендинг о питании | [Открыть](NutriFit/) |
| Chelphoto | Портфолио свадебного фотографа | [Открыть](chelphoto/) |
| Стенография | Сайт фестиваля граффити | [Открыть](graffiti/) |
| Крендель | Сайт пекарни с демонстрационной корзиной | [Открыть](pretzel-bakery/) |
| Стальной Лис | Сайт клуба единоборств | [Открыть](steel-fox/) |

Веб-проекты — демонстрационные статические сайты. Формы и корзины не подключены к обработке реальных заявок или платежей.

### Структура

- `engineering/parametric-tank-generator/` — инженерный кейс, конфигурации, STEP и результаты проверок.
- Папки веб-проектов — самостоятельные HTML/CSS/JS-сайты.
- `docs/design-directions.md` — варианты развития визуальной витрины и изученные референсы.

Для локального просмотра статических сайтов запустите из корня:

```bash
python -m http.server 8000
```

Откройте нужную папку, например `http://localhost:8000/steel-fox/`.

**[GitHub: m0ves](https://github.com/m0ves)**
