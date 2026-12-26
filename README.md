# m0ves — Евгений Молдованов

**Сайты, 3D и инструменты под вашу задачу.** Дизайн и разработка сайтов, предметные модели и рендеры, параметрические CAD-инструменты и автоматизация.

## [Открыть портфолио](https://m0ves.github.io/portfolio/)

Главная — светлая визитка для клиентов: примеры работ, выбор задачи, описание результата и прямой контакт с автором. Переключение направления меняет демонстрацию, состав результата и подсказку, с чего начать. Для первого сообщения достаточно описания задачи и примера; короткий бриф можно составить дополнительно.

**[Обсудить проект в Telegram — @EugenePB](https://t.me/EugenePB)**

## Четыре основных направления

| Направление | Что можно посмотреть | Статус |
| --- | --- | --- |
| **[Веб-дизайн и разработка](https://m0ves.github.io/portfolio/web/)** | Двенадцать веб-работ: девять демо и три сохранённые версии портфолио; живой просмотр и ширина телефона | Веб-демо и авторские эксперименты |
| **[3D-графика и рендер](https://m0ves.github.io/portfolio/visual/)** | FORM 01: оригинальная кинокамера, рендер Blender/Cycles, увеличение деталей, интерактивная модель | Авторский 3D-этюд |
| **[CAD-инструменты](https://m0ves.github.io/portfolio/engineering/)** | Пять генераторов: баки, корпус электроники, модульное хранение, оснастка и витрина; STEP, исходники и результаты проверок | Проверяемый инженерный кейс |
| **[Автоматизация](https://m0ves.github.io/portfolio/automation/)** | Ветвящиеся сценарии Telegram и подготовки документов, карточка задачи, JSON; отдельный прототип AI-маршрута | Интерактивные концепты |

У каждой работы виден её статус. Концепты не представлены как выполненные коммерческие заказы. Браузерные сценарии автоматизации используют подготовленные данные; реальные Telegram-боты не запущены. Конструктор брифа формирует текст для самостоятельной отправки в Telegram.

**Исследования и прототипы:** [CubeSat](https://m0ves.github.io/portfolio/engineering/cubesat/) — визуальная концепция компоновки; [робототехника](https://m0ves.github.io/portfolio/robotics/) — кинематика и траектории; [Motion](https://m0ves.github.io/portfolio/media/) — интерактивный монтажный этюд. Они доступны отдельно от четырёх основных направлений.

На главной WebGL не загружается. Подробные 3D-сцены находятся внутри направлений и в архиве [Orbital](https://m0ves.github.io/portfolio/web/experiments/orbital/).

## FORM 01 — предметная 3D-графика

Отдельный демонстрационный проект в Blender: оригинальная модель кинокамеры с оптикой, накаткой, крепежом, разъёмами, ручкой и дисплеем. Студийный рендер выполнен в Cycles. Для веб-просмотра сохранён оптимизированный GLB с той же геометрией; отражение оптики адаптировано для интерактивного показа.

[![FORM 01 — Optical study](assets/camera-studio.webp)](https://m0ves.github.io/portfolio/visual/)

**[Рендер WEBP](assets/camera-studio.webp)** · **[3D-модель GLB](assets/camera.glb)** · **[Редактируемая сцена Blender](build-tools/camera-source.blend)** · **[Генератор сцены](build-tools/camera_scene.py)** · **[Происхождение и настройки](assets/camera-provenance.json)**

Это визуальное исследование предмета, материалов и света. Конструкция не заявлена как физически изготовленная или инженерно проверенная камера. В модели и рендере нет фотографий заказчика и внешней продуктовой геометрии.

## CubeSat — визуальное исследование компоновки

Авторская процедурная модель: каркас с фасками, два солнечных крыла, 72 фотоэлемента с геометрическими дорожками, шесть плат, крепёж, петли, разъёмы и приборный блок. Пять групп можно изучить по отдельности. Она не является экспортом ранее обсуждавшейся CAD-сборки и не подтверждает её состояние.

**[Открыть сцену](https://m0ves.github.io/portfolio/engineering/cubesat/)** · **[GLB](assets/cubesat.glb)** · **[Рендер](assets/cubesat-poster.webp)** · **[Blender](build-tools/cubesat-source.blend)** · **[Генератор и описание](build-tools/cubesat-readme.md)**

Пропорции каркаса ориентируются на 3U. Соответствие CubeSat Design Specification, работоспособность электроники и лётная готовность этой визуализацией не подтверждаются. Происхождение, единицы и группы описаны в [manifest](assets/cubesat-manifest.json).

## Первый инженерный кейс: параметрический генератор баков

**Один Python/CadQuery-скрипт построил две разные сборки из двух JSON и экспортировал STEP.** Менялись габариты, толщина стенки и положение фланца.

| Параметр корпуса | Высокий вариант | Широкий вариант |
| --- | ---: | ---: |
| Длина × ширина × высота | 740 × 345 × 470 мм | 880 × 500 × 245 мм |
| Толщина стенки | 3,2 мм | 4,5 мм |
| Радиус скругления | 55 мм | 67 мм |
| Центр фланца, X / Y | −22,2 / 0 мм | −220 / +70 мм |
| Валидные CAD-тела | 102 | 97 |

Это размеры **корпуса**, не полного габарита сборки с выступающими элементами. Геометрия проверена в CadQuery и FreeCAD. Открытие исходных STEP в КОМПАС‑3D проверено автором. Генератор является самостоятельным Python-скриптом.

[![Два варианта бака из одного генератора](engineering/parametric-tank-generator/assets/comparison.jpg)](engineering/parametric-tank-generator/README.md)

**[README: установка, запуск и параметры](engineering/parametric-tank-generator/README.md)** · **[Python](engineering/parametric-tank-generator/generate.py)** · **[Проверки](engineering/parametric-tank-generator/verification/README.md)**

| Пример | JSON | Готовый STEP |
| --- | --- | --- |
| Высокий | [tall.json](engineering/parametric-tank-generator/examples/tall.json) | [tall.step](engineering/parametric-tank-generator/examples/step/tall.step) |
| Широкий | [wide.json](engineering/parametric-tank-generator/examples/wide.json) | [wide.step](engineering/parametric-tank-generator/examples/step/wide.step) |

Расчёты прочности, герметичности и готовность к производству этим кейсом не подтверждаются. Разнесённая веб-анимация показывает состав модели и не задаёт технологический порядок сборки. Точные возможности и ограничения описаны в README кейса.

### Откуда 3D и рендеры

GLB и изображения созданы из нашей CAD-геометрии. Используются две отдельные модели, а не масштабирование одного объекта. Фотографии заказчика не используются. Сведения о преобразовании и контрольные суммы находятся в [assets/cad-assets.json](assets/cad-assets.json), скрипты подготовки — в [build-tools](build-tools/README.md).

Веб-просмотр показывает готовые модели. Произвольный JSON преобразуется в STEP локальным Python/CadQuery-генератором по инструкции кейса.

## Новые параметрические CAD-инструменты

- [Корпус электроники](engineering/parametric-enclosure/) — параметры, готовые STEP, исходники и контроль геометрии.
- [Модульная система хранения](engineering/parametric-workshop/) — органайзер мастерской, параметры, экспорт и контрольные примеры.

- [ALIGN](engineering/parametric-fixture/) — параметрический сборочный кондуктор.
- [TESSERA](engineering/parametric-retail/) — конфигурируемая дисплейная стойка.

Это демонстрационные инженерные генераторы; физическое изготовление и испытания не заявлены.

## Веб-портфолио и сохранённые версии

В галерее **двенадцать веб-работ: девять демонстрационных сайтов и три авторские версии портфолио**.

| Проект | Описание | Демо | Код |
| --- | --- | --- | --- |
| FORMA | Конфигуратор мебели с 3D и расчётом | [Открыть](https://m0ves.github.io/portfolio/web/forma-configurator/) | [Исходники](web/forma-configurator/) |
| STRATA ATLAS | Архитектурная витрина с 3D-подбором | [Открыть](https://m0ves.github.io/portfolio/web/strata-atlas/) | [Исходники](web/strata-atlas/) |
| LUMEN | Конфигуратор светильников | [Открыть](https://m0ves.github.io/portfolio/web/lighting-lab/) | [Исходники](web/lighting-lab/) |
| ORBITAL OPS | Рабочее место диспетчера заказов | [Открыть](https://m0ves.github.io/portfolio/web/operations-studio/) | [Исходники](web/operations-studio/) |
| Стальной Лис | Сайт клуба единоборств | [Открыть](https://m0ves.github.io/portfolio/steel-fox/) | [Исходники](steel-fox/) |
| Стенография | Сайт фестиваля граффити | [Открыть](https://m0ves.github.io/portfolio/graffiti/) | [Исходники](graffiti/) |
| Крендель | Витрина пекарни | [Открыть](https://m0ves.github.io/portfolio/pretzel-bakery/) | [Исходники](pretzel-bakery/) |
| NutriFit | Лендинг о питании | [Открыть](https://m0ves.github.io/portfolio/NutriFit/) | [Исходники](NutriFit/) |
| Chelphoto | Портфолио фотографа | [Открыть](https://m0ves.github.io/portfolio/chelphoto/) | [Исходники](chelphoto/) |

Три предыдущие версии этого портфолио сохранены как самостоятельные веб-эксперименты:

- **[Studio / Atlas](https://m0ves.github.io/portfolio/web/experiments/studio-atlas/)** — первая композиция, оба режима доступны по переключателю.
- **[Multiverse](https://m0ves.github.io/portfolio/web/experiments/multiverse/)** — вторая версия, типографический каталог и шесть самостоятельных сцен.
- **[Orbital](https://m0ves.github.io/portfolio/web/experiments/orbital/)** — третья версия: полноэкранная пространственная выставка, семь экспонатов, вращение объектов и переходы к проектам.

Все двенадцать работ доступны через [веб-галерею](https://m0ves.github.io/portfolio/web/). [Описание архивов](design/archives/README.md) · [Принципы Orbital / версии 3](docs/spatial-exhibition.md).

Это демонстрационные статические сайты. Их формы и корзины не обрабатывают реальные заявки и платежи.

[Четыре новых кейса: архитектура, производительность и проверки](docs/portfolio-cases-dec26.md). [Вторая серия: архитектура, производительность и проверки](docs/portfolio-cases-dec27.md). Исходные папки сохранены отдельно от новой оболочки; часть демо использует внешние шрифты, изображения и библиотеки.

## Запуск сайта локально

Для портфолио не нужны сборщик, ключи API или CadQuery. В корне репозитория запустите:

```bash
python -m http.server 8000
```

Откройте **http://localhost:8000/**. Основные направления: `/web/`, `/visual/`, `/engineering/`, `/automation/`. Исследования: `/engineering/cubesat/`, `/robotics/`, `/media/`. Прототип AI-маршрута доступен из автоматизации по `/ai/`. Архивы находятся в `/web/experiments/studio-atlas/`, `/web/experiments/multiverse/` и `/web/experiments/orbital/`.

Сайт нужно открывать по HTTP: загрузка модулей и GLB во внутренних сценах может блокироваться при открытии HTML прямо с диска.

CadQuery требуется только для локального построения новых STEP; отдельная инструкция — в [инженерном кейсе](engineering/parametric-tank-generator/README.md).

### Воспроизведение моделей и рендеров

Генераторы камеры и CubeSat запускаются из корня репозитория в Blender; исходные сцены созданы в Blender 4.3.2:

```bash
blender -b -t 8 --python build-tools/camera_scene.py
blender -b --python build-tools/cubesat-generate.py
```

Для камеры можно пересобрать геометрию без рендера:

```bash
blender -b --python build-tools/camera_scene.py -- --no-render
```

Генератор камеры сохраняет WebP в `assets/`, редактируемую сцену — в `build-tools/`, полноразмерный PNG — в соседнюю папку `<имя-репозитория>-render-output`; путь PNG меняется переменной `FORM_RENDER_OUTPUT`. Для финального преобразования рендера CubeSat в WebP нужен Pillow в Python Blender; детали и быстрый режим описаны в [инструкции CubeSat](build-tools/cubesat-readme.md). Команды подготовки визуализаций из CAD находятся в [build-tools/README.md](build-tools/README.md).

## Структура репозитория

```text
index.html, site.css, site.js    Клиентская главная: услуги, работы и контакт
shared/                         Общая навигация, бриф, шрифты, Three.js-сцена
visual/                         FORM 01: рендер, детали и 3D
web/                            Галерея веб-демо
  experiments/                  Архивы Studio/Atlas, Multiverse и Orbital
engineering/                    Проверяемый CAD-кейс
  parametric-tank-generator/     Python, JSON, STEP и результаты проверок
  cubesat/                      Визуальная концепция космического аппарата
automation/, ai/                Сценарии обработки задач
robotics/                       Кинематика и траектории
media/                          Монтажная визуальная сцена
assets/                         Наши рендеры, GLB и локальные библиотеки
build-tools/                    Исходные сцены Blender и генераторы
```

Сайт работает на статическом GitHub Pages без API-ключей и серверной части. Клиентская главная использует изображения и обычный JavaScript, без автозагрузки WebGL. Three.js и model-viewer хранятся локально и используются во внутренних сценах и архиве Orbital; у кейсов есть рендеры и прямые ссылки на материалы. Поддерживаются управление клавиатурой и `prefers-reduced-motion`; 3D-движок останавливает анимацию в невидимой вкладке. Старые `?view=studio` и `?view=atlas` открывают сохранённую первую версию.

## Публикация

После изменения CSS или JavaScript обновите версии подключений, чтобы посетители получили актуальные файлы из кеша:

```bash
python build-tools/version-assets.py
```

Скрипт обрабатывает 31 публичную страницу: сохраняет оформление, версионирует локальные CSS и подключаемые JS, а также формирует import map для собственных ES-модулей. Исходные модули, vendor и бинарные модели не изменяются. Режим `--check` проверяет версии без записи и входит в сборку. Новые CSS/JS загружаются с контрольным ключом хеша; динамические JSON, от которых зависит геометрия, запрашиваются с повторной проверкой кеша.

[GitHub Actions workflow](.github/workflows/pages.yml) проверяет синтаксис, локальные ресурсы, контрольные суммы CAD и детерминированные тесты приложений, затем публикует статику в GitHub Pages при push в `main`. Для расширенной проверки предусмотрены ручные [браузерный аудит](.github/workflows/portfolio-browser-audit.yml) и [CAD-аудит](.github/workflows/portfolio-cad-audit.yml). Источник Pages — **GitHub Actions**. Серверной части нет.

## Независимый аудит

[Измерения, выявленные дефекты, исправления и ограничения](docs/portfolio-audit-dec27.md) · [Карта 17 основных страниц](sitemap.xml).

## Зависимости и материалы

- **[Three.js](https://threejs.org/)**, локальная версия 0.187.0, MIT: [лицензия](assets/vendor/three/LICENSE), [контракт сцены](shared/orbit-scene.README.md).
- **[`<model-viewer>`](https://github.com/google/model-viewer)**, локальная копия 4.4.0, Apache License 2.0: [лицензия](assets/vendor/LICENSE).
- **Onest** и **Unbounded**, локальные переменные шрифты из [Google Fonts](https://github.com/google/fonts), SIL Open Font License: [Onest](shared/fonts/OFL-Onest.txt), [Unbounded](shared/fonts/OFL-Unbounded.txt). Производные поднаборы Portfolio Brand/Display получены из оригинального Unbounded ([скрипт](build-tools/derive-fonts.py)); исходный шрифт и лицензия сохранены.
- Лицензии библиотек и шрифтов относятся к соответствующим зависимостям, а не автоматически ко всем материалам портфолио.
- [Референсы клиентской главной](docs/client-landing-references.md) · [Принципы архивной версии Orbital](docs/spatial-exhibition.md) · [Референсы предыдущего дизайна](docs/design-directions.md). Чужие бренды, 3D-ассеты и тексты не используются как наши работы.

**[Обсудить проект: @EugenePB](https://t.me/EugenePB)** · **[GitHub: m0ves](https://github.com/m0ves)**
